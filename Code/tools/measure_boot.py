# time = clock functions (current time, sleep); boto3 = talk to AWS
import time
import boto3

# log in with the same profile and region as scaler.py
session = boto3.Session(profile_name="eigen", region_name="ap-south-1")

# one client for the Auto Scaling Group, one for the load balancer
asg = session.client("autoscaling")
elb = session.client("elbv2")

# look up our target group by name; AWS needs its long ID (ARN), not the name
groups = elb.describe_target_groups(Names=["eigen-tg"])
tg_arn = groups["TargetGroups"][0]["TargetGroupArn"]

# count how many servers the load balancer currently calls "healthy"
def healthy_count():
    # ask the load balancer for the health of every server in the group
    targets = elb.describe_target_health(TargetGroupArn=tg_arn)["TargetHealthDescriptions"]
    # start counting from zero
    count = 0
    # go through each server one by one
    for t in targets:
        # if this one is healthy, add 1
        if t["TargetHealth"]["State"] == "healthy":
            count = count + 1
    # give back the total
    return count

# remember the time right now (in seconds) so we can measure from here
start = time.time()

# ask the ASG for 2 servers (it already has 1, so it launches 1 new one)
asg.set_desired_capacity(AutoScalingGroupName="eigen-asg", DesiredCapacity=2)
print("Asked for 2 servers, waiting...")

# check the healthy count once now
healthy = healthy_count()

# keep looping while fewer than 2 are healthy
while healthy < 2:
    # wait 10 seconds so we don't spam AWS
    time.sleep(10)
    # check again
    healthy = healthy_count()
    # show progress: seconds passed and how many are healthy
    print(f"{time.time() - start:.0f} s: {healthy} healthy")

# loop ended, so 2 are healthy; print the total time
print(f"New server ready after {time.time() - start:.0f} seconds")