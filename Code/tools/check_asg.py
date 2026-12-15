import boto3

session = boto3.Session(profile_name="eigen", region_name="ap-south-1")
client = session.client("autoscaling")

response = client.describe_auto_scaling_groups(AutoScalingGroupNames=["eigen-asg"])

group = response["AutoScalingGroups"][0]

print("Desired:", group["DesiredCapacity"])
print("Min:", group["MinSize"])
print("Max:", group["MaxSize"])
print("Servers in group:", len(group["Instances"]))