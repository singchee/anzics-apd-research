# setup_r.R
# For people who installed R from CRAN (https://cran.r-project.org) instead of using
# environment.yml. Run once:  Rscript apd_kit/setup_r.R
needed <- c("lme4", "jsonlite", "arrow")
missing <- needed[!needed %in% rownames(installed.packages())]
if (length(missing)) install.packages(missing, repos = "https://cloud.r-project.org")
cat("R", paste(R.version$major, R.version$minor, sep = "."), "| lme4", as.character(packageVersion("lme4")), "\n")
