resource "aws_lb_target_group" "eigen" {
  name        = "eigen-tg"
  port        = 8080
  protocol    = "HTTP"
  vpc_id      = aws_vpc.eigen.id
  target_type = "instance"

  deregistration_delay = 30

  health_check {
    path                = "/health"
    matcher             = "200"
    interval            = 15
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }

  tags = { Name = "eigen-tg" }
}

resource "aws_lb" "eigen" {
  name               = "eigen-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = aws_subnet.public[*].id

  drop_invalid_header_fields = true
  enable_deletion_protection = false

  tags = { Name = "eigen-alb" }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.eigen.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.eigen.arn
  }
}