# boto3 = talk to AWS
import boto3
# the error types Boto3 raises: ClientError = AWS said no, BotoCoreError = couldn't reach AWS
from botocore.exceptions import ClientError, BotoCoreError

# the Auto Scaling Group we control (same name as in settings.toml)
ASG_NAME = "eigen-asg"

# log in with our profile, in Mumbai
session = boto3.Session(profile_name="eigen", region_name="ap-south-1")
# the client that talks to Auto Scaling
client = session.client("autoscaling")


# fetch our ASG's details (desired, min, max, servers)
def get_group():
    # ask AWS about the group with this name
    response = client.describe_auto_scaling_groups(AutoScalingGroupNames=[ASG_NAME])
    # AWS always answers with a list, even for one name
    groups = response["AutoScalingGroups"]
    # empty list = no group with that name
    if not groups:
        # hand back "nothing" instead of crashing on [0]
        return None
    # our group is the first (and only) item
    return groups[0]


# change the number of servers
# gives back 3 things: (worked?, servers before, servers after)
def scale_to(target):
    # everything that talks to AWS goes inside "try"
    try:
        # get the group's current details
        group = get_group()

        # group not found: report it and give up for this cycle
        if group is None:
            print(f"ERROR: Auto Scaling Group '{ASG_NAME}' not found")
            return False, None, None

        # how many servers it's set to now
        current = group["DesiredCapacity"]
        # the lowest and highest allowed (set in Terraform)
        low = group["MinSize"]
        high = group["MaxSize"]

        # squeeze the target into the allowed range (e.g. 7 -> 5, 0 -> 1)
        safe_target = min(high, max(low, target))

        # tell us if the target had to be changed
        if safe_target != target:
            print(f"Asked for {target}, but limits are {low}-{high}, so using {safe_target}")

        # already there: don't bother AWS
        if safe_target == current:
            print(f"Already at {current}, nothing to do")
            return True, current, current

        # the real change: tell the ASG the new number
        client.set_desired_capacity(AutoScalingGroupName=ASG_NAME, DesiredCapacity=safe_target)
        print(f"Scaled from {current} to {safe_target}")
        # worked, from current, to safe_target
        return True, current, safe_target

    # AWS refused (wrong name, no permission, ...)
    except ClientError as error:
        # pull out AWS's error code and message
        code = error.response["Error"]["Code"]
        message = error.response["Error"]["Message"]
        print(f"ERROR from AWS ({code}): {message}")
        return False, None, None

    # couldn't reach AWS at all (no internet, expired login, ...)
    except BotoCoreError as error:
        print(f"ERROR connecting to AWS: {error}")
        return False, None, None
