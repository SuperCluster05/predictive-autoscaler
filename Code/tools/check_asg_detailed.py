# Load the Boto3 library
import boto3

# Create a session: use the "eigen" login profile and the Mumbai region
session = boto3.Session(profile_name="eigen", region_name="ap-south-1")
# From that session, make a client that talks to Auto Scaling
client = session.client("autoscaling")

# Ask AWS for details of our ASG (plural option, so the name goes in a list)
response = client.describe_auto_scaling_groups(AutoScalingGroupNames=["eigen-asg"])

# The reply is a dictionary; "AutoScalingGroups" holds a list of groups. We asked for one, so take item [0]
group = response["AutoScalingGroups"][0]

# Print the numbers we care about
print("Desired:", group["DesiredCapacity"])
print("Min:", group["MinSize"])
print("Max:", group["MaxSize"])
# "Instances" is a list of servers; len() counts them
print("Servers in group:", len(group["Instances"]))