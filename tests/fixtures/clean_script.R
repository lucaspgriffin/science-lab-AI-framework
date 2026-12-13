library(dplyr)
library(here)

detections <- readRDS(here("data", "detections.rds"))
daily <- detections |>
  count(station, date)
