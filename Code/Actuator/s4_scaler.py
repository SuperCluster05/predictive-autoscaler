import boto3
from botocore.exceptions import ClientError, BotoCoreError

from config.loader import settings

AWS = settings["aws"]

ASG_NAME = AWS["asg_name"]

session = boto3.Session(profile_name=AWS["profile"], region_name=AWS["region"])
client = session.client("autoscaling")


def get_group():
    response = client.describe_auto_scaling_groups(AutoScalingGroupNames=[ASG_NAME])
    groups = response["AutoScalingGroups"]
    if not groups:
        return None
    return groups[0]


def scale_to(target, group):
    try:
        if group is None:
            print(f"ERROR: Auto Scaling Group '{ASG_NAME}' not found")
            return False, None, None

        current = group["DesiredCapacity"]
        low = group["MinSize"]
        high = group["MaxSize"]

        safe_target = min(high, max(low, target))

        if safe_target != target:
            print(f"Asked for {target}, but limits are {low}-{high}, so using {safe_target}")

        if safe_target == current:
            print(f"Already at {current}, nothing to do")
            return True, current, current

        client.set_desired_capacity(AutoScalingGroupName=ASG_NAME, DesiredCapacity=safe_target)
        print(f"Scaled from {current} to {safe_target}")
        return True, current, safe_target

    except ClientError as error:
        code = error.response["Error"]["Code"]
        message = error.response["Error"]["Message"]
        print(f"ERROR from AWS ({code}): {message}")
        return False, None, None

    except BotoCoreError as error:
        print(f"ERROR connecting to AWS: {error}")
        return False, None, None
