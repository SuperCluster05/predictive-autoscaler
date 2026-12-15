from datetime import datetime, timedelta, timezone
from functools import cache

import boto3

from config.loader import settings

AWS = settings["aws"]

session = boto3.Session(profile_name=AWS["profile"], region_name=AWS["region"])
elb = session.client("elbv2")
cloudwatch = session.client("cloudwatch")


@cache
def alb_name_for_cloudwatch():
    lb = elb.describe_load_balancers(Names=[AWS["alb_name"]])["LoadBalancers"][0]
    return lb["LoadBalancerArn"].split("loadbalancer/")[1]


def last_windows(count=6):
    end = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(minutes=2)
    start = end - timedelta(minutes=count)

    response = cloudwatch.get_metric_statistics(
        Namespace="AWS/ApplicationELB",
        MetricName="RequestCount",
        Dimensions=[{"Name": "LoadBalancer", "Value": alb_name_for_cloudwatch()}],
        StartTime=start,
        EndTime=end,
        Period=60,
        Statistics=["Sum"],
    )

    by_minute = {}
    for point in response["Datapoints"]:
        by_minute[point["Timestamp"]] = int(point["Sum"])

    windows = []
    for i in range(count):
        minute = start + timedelta(minutes=i)
        windows.append(by_minute.get(minute, 0))
    return windows
