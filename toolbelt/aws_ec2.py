# toolbelt/aws_ec2.py
import time, logging
import botocore  # make sure botocore is available via boto3 install
log = logging.getLogger("ec2")

def ssm_run(session, instance_id, commands, timeout=900, poll_interval=2.0):
    """Run shell commands on an instance via SSM and wait for completion."""
    ssm = session.client("ssm")

    # Ensure list[str]
    cmd_list = commands if isinstance(commands, list) else [commands]

    # 1) Send the command
    resp = ssm.send_command(
        InstanceIds=[instance_id],
        DocumentName="AWS-RunShellScript",
        Parameters={"commands": cmd_list},
        CloudWatchOutputConfig={"CloudWatchOutputEnabled": False},
    )
    cmd_id = resp["Command"]["CommandId"]
    start = time.time()

    # 2) Give SSM a moment to create the invocation
    time.sleep(poll_interval)

    # 3) Poll until terminal state; tolerate InvocationDoesNotExist
    last_status = None
    while True:
        try:
            out = ssm.get_command_invocation(CommandId=cmd_id, InstanceId=instance_id)
            status = out.get("Status")
            if status != last_status:
                log.info(f"SSM {cmd_id} status={status}")
                last_status = status

            if status in ("Success", "Cancelled", "Failed", "TimedOut"):
                return {
                    "command_id": cmd_id,
                    "status": status,
                    "stdout_tail": (out.get("StandardOutputContent") or "")[-4000:],
                    "stderr_tail": (out.get("StandardErrorContent") or "")[-4000:],
                }
        except botocore.exceptions.ClientError as e:
            # Invocation might not exist yet; keep polling unless another error
            code = e.response.get("Error", {}).get("Code")
            if code != "InvocationDoesNotExist":
                raise

        if time.time() - start > timeout:
            return {"command_id": cmd_id, "status": "TimedOut"}

        time.sleep(poll_interval)


def deploy_from_s3(session, *, instance_id, bucket, prefix, tag,
                   mode, container_name, host_port, container_port):
    cmds = [
        "set -eu",
        # ensure aws cli v2 (Ubuntu 24.04: use snap)
        "command -v aws >/dev/null 2>&1 || (sudo snap install aws-cli --classic && sudo ln -sf /snap/bin/aws /usr/local/bin/aws)",
        "sudo mkdir -p /opt/app/releases /opt/app/current",
        f"aws s3 cp s3://{bucket}/{prefix}/{tag}/app.tar.gz /opt/app/releases/app.tar.gz",
        "sudo tar -xzf /opt/app/releases/app.tar.gz -C /opt/app/current --strip-components 1",
    ]
    if mode == 'docker':
        cmds += [
            # start docker even in SSM shell
            "sudo systemctl start docker || sudo service docker start || (nohup sudo dockerd > /var/log/dockerd.log 2>&1 & sleep 3)",
            "cd /opt/app/current",
            f"sudo docker build -t {container_name}:{tag} .",
            f"sudo docker rm -f {container_name} || true",
            f"sudo docker run -d --name {container_name} -p {host_port}:{container_port} {container_name}:{tag}",
        ]
    else:
        cmds += [
            "cd /opt/app/current",
            "python3 -m venv .venv",
            ". .venv/bin/activate",
            "pip install -r requirements.txt",
            "sudo systemctl restart myapp.service",
        ]
    return ssm_run(session, instance_id, cmds)


# toolbelt/aws_ec2.py
def docker_logs(session, *, instance_id, container, tail=200, since="30m"):
    """
    Return recent docker logs from the EC2 instance via SSM.
    `since` accepts Docker durations like '10m', '1h', '2h'.
    """
    cmd = f"set -eu; docker logs --since {since} --tail {tail} {container} 2>&1 || true"
    return ssm_run(session, instance_id, [cmd])

