# Infrastructure (Terraform)

Builds the whole AWS sandbox in `ap-south-1` (Mumbai) and deletes it again with one command.

| File | What it builds |
|---|---|
| `01_network.tf` | Provider and tags, a VPC (10.73.42.0/24), 2 public subnets in 2 zones, internet gateway, route table; locks the default security group |
| `02_in_out.tf` | Security groups: the load balancer takes port 80 from anyone, the servers take port 8080 only from the load balancer, servers can go out on 443 |
| `03_session_man.tf` | IAM role so you can open a shell with AWS Session Manager (no SSH port, no SSH keys) |
| `04_Server_blueprint.tf` | Launch template: Amazon Linux 2023, t3.micro, 8 GB encrypted disk, IMDSv2 required; `user_data.sh` installs Flask + Gunicorn and starts the test site |
| `05_Load_Balancer.tf` | Application Load Balancer, port 80 listener, target group with a `/health` check every 15 s |
| `06_Auto_Scaling.tf` | Auto Scaling group: min 1, max 5 (same as the cost cap), 1-minute group metrics; ignores desired-capacity changes so Terraform does not undo the controller |
| `07_Fallback.tf` | CloudWatch alarm on requests per server (over 1,800 a minute for 2 minutes), step scaling +1 or +2 servers, SNS email topic |
| `08_Budget.tf` | $5 monthly budget, emails at 80% of actual spend and when the forecast passes 100% |
| `99_outputs.tf` | Prints the website address and other values after `apply` |

## Use

```powershell
copy terraform.tfvars.example terraform.tfvars   # then put your email in it
terraform init
terraform apply      # type yes; AWS sends an SNS confirmation email, click "Confirm subscription" once
terraform output -raw website_url
terraform destroy    # always, when you finish
```

The AWS profile name is set in `01_network.tf` (`profile = "eigen"`) and in `Code/config/settings.toml`. Change both to your own profile.

## Keep private

`terraform.tfstate`, its backup and `terraform.tfvars` hold account details and your email. They are in `.gitignore`; never commit or share them. `terraform output` can print the account ID, so do not paste its full output anywhere.
