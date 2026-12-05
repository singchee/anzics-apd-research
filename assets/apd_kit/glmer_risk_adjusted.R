# glmer_risk_adjusted.R
#
# Risk-adjusted mortality model for APD-format data:
#   outcome ~ ANZROD + exposure(s) + site classification [+ year] + (1 | site)
# It writes back only aggregate results: odds ratios, how much sites differ, and counts.
#
# The pattern comes from the ANZICS socioeconomic status paper (singchee/ANZICS-SES,
# "03 Mixed Effects Regression"). One change from the published code: ANZROD enters on
# the log-odds scale by default (anzrod_form = "logit"), because a predicted risk works
# as a straight line on the log-odds scale, not on the probability scale.
# Set anzrod_form = "raw" to reproduce the published model exactly.
#
# Normally called from Python by apd_kit/r_glmer.py (same folder). To run it alone:
#   Rscript glmer_risk_adjusted.R spec.json model_rows.csv out_dir

suppressPackageStartupMessages({
  library(lme4)
  library(jsonlite)
  library(splines)
})

args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 3) {
  stop("usage: Rscript glmer_risk_adjusted.R spec.json model_rows.csv out_dir")
}
spec <- fromJSON(args[1])
# parquet is read directly by arrow (fast on millions of rows); CSV is the fallback
if (grepl("\\.parquet$", args[2])) {
  dat <- as.data.frame(arrow::read_parquet(args[2]))
} else {
  dat <- read.csv(args[2], stringsAsFactors = FALSE)
}
out_dir <- args[3]

# a missing setting falls back to the default used in the SES paper
setting <- function(x, default) if (is.null(x)) default else x
anzrod_col  <- setting(spec$anzrod, "ANZROD")
anzrod_form <- setting(spec$anzrod_form, "logit")
site_col    <- setting(spec$site, "SiteID")
n_agq       <- setting(spec$nAGQ, 1)
min_cell    <- setting(spec$min_cell, 5)
# an empty JSON list arrives as list(), so flatten to a plain character vector
exposures   <- as.character(unlist(setting(spec$exposures, character(0))))
covariates  <- as.character(unlist(setting(spec$covariates, character(0))))
factor_refs <- setting(spec$factors, list())
outcome     <- spec$outcome

# ---------------------------------------------------------------------------
# 1. Rows: keep complete cases for the model variables, and count what was dropped
# ---------------------------------------------------------------------------
model_vars <- unique(c(outcome, anzrod_col, site_col, exposures, covariates))
rows_supplied <- nrow(dat)
dat <- dat[complete.cases(dat[, model_vars, drop = FALSE]), model_vars, drop = FALSE]
rows_dropped_missing <- rows_supplied - nrow(dat)

if (!all(dat[[outcome]] %in% c(0, 1))) stop("the outcome must be coded 0/1")
if (any(dat[[anzrod_col]] < 0 | dat[[anzrod_col]] > 1)) stop("ANZROD must be a probability between 0 and 1")

# ---------------------------------------------------------------------------
# 2. Factors and reference levels, set in the data so term names stay readable
#    (relevel() inside the formula gives terms like "relevel(IRSEAD, ref = 10)3")
# ---------------------------------------------------------------------------
for (v in names(factor_refs)) {
  dat[[v]] <- factor(dat[[v]])
  ref <- as.character(factor_refs[[v]])
  if (!ref %in% levels(dat[[v]])) stop(paste0("reference level '", ref, "' not found in ", v))
  dat[[v]] <- relevel(dat[[v]], ref = ref)
}
dat[[site_col]] <- factor(dat[[site_col]])

# ---------------------------------------------------------------------------
# 3. ANZROD term
#    logit        : log-odds of ANZROD, straight line (default)
#    logit_spline : log-odds of ANZROD with a natural spline (4 df), if calibration bends
#    raw          : ANZROD probability as supplied (reproduces the SES paper)
# ---------------------------------------------------------------------------
eps <- 1e-4  # stops a risk of exactly 0 or 1 becoming an infinite log-odds
dat$anzrod_logit <- qlogis(pmin(pmax(dat[[anzrod_col]], eps), 1 - eps))
anzrod_term <- switch(anzrod_form,
  logit        = "anzrod_logit",
  logit_spline = "ns(anzrod_logit, df = 4)",
  raw          = anzrod_col,
  stop("anzrod_form must be logit, logit_spline or raw")
)

fixed_terms <- c(anzrod_term, exposures, covariates)
model_formula <- as.formula(paste(
  outcome, "~", paste(fixed_terms, collapse = " + "), "+ (1 |", site_col, ")"
))

# ---------------------------------------------------------------------------
# 4. Fit with the bobyqa optimiser (as in the SES paper) and nAGQ = 1 by default
#    (nAGQ = 1 is the Laplace approximation, lme4's default; nAGQ = 0 is a faster
#     approximation the SES paper used, worth it only if a model takes too long)
# ---------------------------------------------------------------------------
warning_messages <- character(0)
fit <- withCallingHandlers(
  glmer(model_formula, data = dat, family = binomial,
        control = glmerControl(optimizer = "bobyqa"), nAGQ = n_agq),
  warning = function(w) {
    warning_messages <<- c(warning_messages, conditionMessage(w))
    invokeRestart("muffleWarning")
  }
)

# ---------------------------------------------------------------------------
# 5. Fixed effects as odds ratios with Wald 95% intervals
#    (profile intervals are too slow on hundreds of thousands of rows)
# ---------------------------------------------------------------------------
est <- fixef(fit)
se <- sqrt(diag(as.matrix(vcov(fit))))
fixed_effects <- data.frame(
  term = names(est),
  log_odds = unname(est),
  se = unname(se),
  odds_ratio = exp(unname(est)),
  ci_low = exp(unname(est) - qnorm(0.975) * unname(se)),
  ci_high = exp(unname(est) + qnorm(0.975) * unname(se)),
  p_value = 2 * pnorm(-abs(unname(est) / unname(se)))
)

# ---------------------------------------------------------------------------
# 6. Rows and events behind each factor level; counts below min_cell are hidden
#    and the level is marked, not pooled (pooling is the analyst's decision)
# ---------------------------------------------------------------------------
level_counts <- do.call(rbind, lapply(names(factor_refs), function(v) {
  n <- tapply(dat[[outcome]], dat[[v]], length)
  events <- tapply(dat[[outcome]], dat[[v]], sum)
  data.frame(variable = v, level = names(n), term = paste0(v, names(n)),
             is_reference = names(n) == as.character(factor_refs[[v]]),
             rows = as.integer(n), events = as.integer(events))
}))
if (is.null(level_counts)) {
  level_counts <- data.frame(variable = character(0), level = character(0), term = character(0),
                             is_reference = logical(0), rows = integer(0), events = integer(0))
}
level_counts$below_min_cell <- level_counts$rows < min_cell | level_counts$events < min_cell
level_counts$rows[level_counts$below_min_cell] <- NA
level_counts$events[level_counts$below_min_cell] <- NA
fixed_effects$below_min_cell <- fixed_effects$term %in% level_counts$term[level_counts$below_min_cell]

# ---------------------------------------------------------------------------
# 7. How much sites differ: site variance and the median odds ratio
#    (median odds ratio, Merlo: the typical odds ratio between two random sites
#     for the same patient)
# ---------------------------------------------------------------------------
site_variance <- as.data.frame(VarCorr(fit))$vcov[1]
median_odds_ratio <- exp(sqrt(2 * site_variance) * qnorm(0.75))

model_summary <- data.frame(
  item = c("formula", "anzrod_form", "nAGQ", "rows_supplied", "rows_dropped_missing",
           "rows_used", "events", "sites", "site_variance", "median_odds_ratio",
           "fit_warnings", "R_version", "lme4_version"),
  value = c(paste(deparse(model_formula), collapse = " "), anzrod_form, n_agq, rows_supplied,
            rows_dropped_missing, nrow(dat), sum(dat[[outcome]]), nlevels(dat[[site_col]]),
            signif(site_variance, 4), signif(median_odds_ratio, 4),
            if (length(warning_messages)) paste(warning_messages, collapse = " | ") else "none",
            paste(R.version$major, R.version$minor, sep = "."), as.character(packageVersion("lme4")))
)

write.csv(fixed_effects, file.path(out_dir, "fixed_effects.csv"), row.names = FALSE)
write.csv(level_counts, file.path(out_dir, "level_counts.csv"), row.names = FALSE)
write.csv(model_summary, file.path(out_dir, "model_summary.csv"), row.names = FALSE)
