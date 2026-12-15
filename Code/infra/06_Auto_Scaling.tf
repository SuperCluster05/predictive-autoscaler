resource "aws_autoscaling_group" "eigen" {
  name = "eigen-asg"

  min_size         = 1
  # cost limit: keep this the SAME as max_servers_allowed in config/settings.toml
  # (the fallback alarm can never add servers above max_size)
  max_size         = 5
  desired_capacity = 1

  vpc_zone_identifier = aws_subnet.public[*].id
  target_group_arns   = [aws_lb_target_group.eigen.arn]

  health_check_type         = "ELB"
  health_check_grace_period = 300
  default_instance_warmup   = 120

  launch_template {
    id      = aws_launch_template.eigen.id
    version = "$Latest"
  }

  instance_refresh {
    strategy = "Rolling"
    preferences {
      min_healthy_percentage = 50
    }
  }

  enabled_metrics = [
    "GroupDesiredCapacity",
    "GroupInServiceInstances",
    "GroupPendingInstances",
    "GroupTerminatingInstances",
    "GroupTotalInstances",
  ]
  metrics_granularity = "1Minute"

  tag {
    key                 = "Name"
    value               = "eigen-web"
    propagate_at_launch = true
  }
  tag {
    key                 = "Project"
    value               = "eigen-scalers"
    propagate_at_launch = true
  }

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}