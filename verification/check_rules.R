# 從專案根目錄執行 Rscript --vanilla verification/check_rules.R。
# 只用 R 內建函式，從每件作品占據的名次區間獨立計算得點。
rank_points <- function(x, k) {
  n <- length(x)
  if (length(k) != 1L || !is.finite(k) || k != floor(k) || k < 1 || k > n) {
    stop("invalid depth")
  }
  if (any(!is.finite(x))) stop("invalid score")
  positions <- seq_len(n)
  schedule <- ifelse(positions <= k, n - positions, (n - k - 1) / 2)
  first <- rank(-x, ties.method = "min")
  last <- rank(-x, ties.method = "max")
  vapply(seq_along(x), function(i) mean(schedule[first[i]:last[i]]), numeric(1))
}

rating <- function(x, levels) {
  stopifnot(levels %in% c(5, 10, 100), all(x >= 20 & x <= 100))
  # 使用相鄰兩級的分界點，與 Python 的等距換算互相核對。
  boundaries <- 20 + 80 * (seq_len(levels - 1L) - 0.5) / (levels - 1L)
  1L + findInterval(x, boundaries)
}

group_score <- function(target, groups) {
  if (target %in% names(groups)) stop("self review")
  mean(vapply(groups, mean, numeric(1)))
}

pair_accuracy <- function(reference, score) {
  stopifnot(length(reference) == length(score))
  d <- outer(reference, reference, "-")
  valid <- upper.tri(d) & d != 0
  if (!any(valid)) return(NA_real_)
  predicted <- outer(score, score, "-")
  mean((1 + sign(d[valid]) * sign(predicted[valid])) / 2)
}

rank_change <- function(first, second) {
  stopifnot(length(first) == length(second))
  mean(abs(rank(-first, ties.method = "average") - rank(-second, ties.method = "average")))
}

check <- function(id, actual, expected) {
  if (length(actual) != length(expected) || any(!is.finite(actual)) ||
      any(abs(actual - expected) > 1e-9)) {
    stop(id, " differs from the hand calculation")
  }
  cat(id, paste(sprintf("%.9f", actual), collapse = ","), "\n", sep = " ")
}

check_rejection <- function(id, expr, reason) {
  message <- tryCatch({force(expr); ""}, error = conditionMessage)
  if (!identical(message, reason)) stop(id, " unexpected result")
  cat(id, "REJECTED\n")
}

check("T01", rank_points(c(90, 80, 70, 60, 50), 2), c(4, 3, 1, 1, 1))
check("T02", rank_points(c(90, 80, 80, 60, 50), 2), c(4, 2, 2, 1, 1))
check("T03", rank_points(rep(70, 5), 2), rep(2, 5))
check("T04", rank_points(15:1, 2), c(14, 13, rep(6, 13)))
totals <- vapply(c(2, 3, 5, 10, 15), function(k) sum(rank_points(15:1, k)), numeric(1))
check("T05", totals, rep(105, 5))

weights <- c(15, 25, 25, 15, 10, 10)
observed <- c(90, 70, 50, 80, 40, 60)
weighted <- weighted.mean(observed, weights)
rubric <- weighted.mean(20 * rating(observed, 5), weights)
check("T06", c(weighted, rubric), c(65.5, 72))
grade <- rating(weighted, 10)
check("T07", c(grade, seq(20, 100, length.out = 10)[grade]), c(6, 580/9))
check("T08", group_score("C", list(A = 80, B = rep(100, 4))), 90)

panel <- c(90, 70, 70, 80)
reference <- c(90, 80, 70, 60)
check("T09", pair_accuracy(reference, panel), 7/12)
check("T10", pair_accuracy(c(80, 80, 50), c(40, 90, 60)), 0.5)
stopifnot(is.na(pair_accuracy(rep(80, 3), c(90, 80, 70))))
cat("T11 NA\n")
check("T12", rank_change(panel, reference), 1)

ordinary <- c(88, 82, 76, 70, 64)
check("T13", rank_change(ordinary, ordinary + 8), 0)
high <- c(99, 95, 72, 60, 50)
check("T14", rank_change(high, pmin(100, high + 8)), 0.2)
check_rejection("T15", group_score("A", list(A = 80, B = 90)), "self review")
check_rejection("T16", rank_points(c(90, 80, 70, 60, 50), 6), "invalid depth")
