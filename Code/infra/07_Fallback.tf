resource "aws_autoscaling_policy" "fallback_up" {
  name                   = "eigen-fallback-scale-out"
  autoscaling_group_name = aws_autoscaling_group.eigen.name
  policy_type            = "StepScaling"
  adjustment_type        = "ChangeInCapacity"

  # +1 server for 1800-2040 per server, +2 above 2040 (the real max)
  step_adjustment {
    metric_interval_lower_bound = 0
    metric_interval_upper_bound = 240
    scaling_adjustment          = 1
  }

  step_adjustment {
    metric_interval_lower_bound = 240
    scaling_adjustment          = 2
  }
}

resource "aws_cloudwatch_metric_alarm" "fallback_busy" {
  alarm_name          = "eigen-fallback-busy-servers"
  alarm_description   = "Fallback: more than 1800 requests/min (30/s) per server for 2 minutes"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "RequestCountPerTarget"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 2
  # emergency line: above the controller's safe line (1440 = 24/s) and below the real max (2040 = 34/s),
  # so the alarm only acts when the forecast really fails (at 1440 both fought, Runs 2-4)
  threshold           = 1800
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"

  dimensions = {
    TargetGroup  = aws_lb_target_group.eigen.arn_suffix
    LoadBalancer = aws_lb.eigen.arn_suffix
  }

  # add servers AND email the admin (FR7: alert when the servers are overloaded)
  alarm_actions = [aws_autoscaling_policy.fallback_up.arn, aws_sns_topic.alerts.arn]
}

# FR7 alerts: an email topic; AWS sends a confirmation email first, click "Confirm subscription" once
resource "aws_sns_topic" "alerts" {
  name = "eigen-alerts"
}

resource "aws_sns_topic_subscription" "alerts_email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}
