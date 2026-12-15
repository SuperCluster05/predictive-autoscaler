data "aws_caller_identity" "current" {}

output "account_id" {
  value = data.aws_caller_identity.current.account_id
}

output "region" {
  value = var.region
}

output "vpc_id" {
  value = aws_vpc.eigen.id
}

output "vpc_cidr" {
  value = aws_vpc.eigen.cidr_block
}

output "availability_zones" {
  value = aws_subnet.public[*].availability_zone
}

output "public_subnet_ids" {
  value = aws_subnet.public[*].id
}

output "public_subnets" {
  value = {
    for s in aws_subnet.public : s.tags["Name"] => {
      id   = s.id
      cidr = s.cidr_block
      az   = s.availability_zone
    }
  }
}

output "internet_gateway_id" {
  value = aws_internet_gateway.eigen.id
}

output "public_route_table_id" {
  value = aws_route_table.public.id
}
output "alb_sg_id" {
  value = aws_security_group.alb.id
}

output "ec2_sg_id" {
  value = aws_security_group.ec2.id
}
output "launch_template_id" {
  value = aws_launch_template.eigen.id
}

output "launch_template_version" {
  value = aws_launch_template.eigen.latest_version
}

output "server_ami_id" {
  value = nonsensitive(data.aws_ssm_parameter.al2023.value)
}
data "aws_instances" "web" {
  instance_tags = {
    "aws:autoscaling:groupName" = aws_autoscaling_group.eigen.name
  }
  instance_state_names = ["pending", "running"]
}

output "website_url" {
  value = "http://${aws_lb.eigen.dns_name}"
}

output "alb_dns_name" {
  value = aws_lb.eigen.dns_name
}

output "alb_arn_suffix" {
  value = aws_lb.eigen.arn_suffix
}

output "target_group_arn_suffix" {
  value = aws_lb_target_group.eigen.arn_suffix
}

output "asg_name" {
  value = aws_autoscaling_group.eigen.name
}

output "asg_min" {
  value = aws_autoscaling_group.eigen.min_size
}

output "asg_max" {
  value = aws_autoscaling_group.eigen.max_size
}

output "instance_ids" {
  value = data.aws_instances.web.ids
}

output "instance_private_ips" {
  value = data.aws_instances.web.private_ips
}

output "instance_public_ips" {
  value = data.aws_instances.web.public_ips
}