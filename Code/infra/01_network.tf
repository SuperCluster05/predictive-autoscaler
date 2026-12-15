terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region  = var.region
  profile = "eigen"
  default_tags {
    tags = {
      Project     = "eigen-scalers"
      Owner       = "abhishek"
      Environment = "sandbox"
      ManagedBy   = "terraform"
    }
  }
}

variable "region" {
  default = "ap-south-1"
}

variable "vpc_cidr" {
  default = "10.73.42.0/24"
}

data "aws_availability_zones" "available" {
  state = "available"
}

resource "aws_vpc" "eigen" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "eigen-vpc" }
}

resource "aws_default_security_group" "default" {
  vpc_id = aws_vpc.eigen.id
  tags   = { Name = "eigen-default-sg-locked" }
}

resource "aws_internet_gateway" "eigen" {
  vpc_id = aws_vpc.eigen.id
  tags   = { Name = "eigen-igw" }
}

resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.eigen.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 2, count.index)
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true
  tags                    = { Name = "eigen-public-${count.index + 1}", Tier = "public" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.eigen.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.eigen.id
  }
  tags = { Name = "eigen-public-rt" }
}

resource "aws_route_table_association" "public" {
  count          = 2
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}