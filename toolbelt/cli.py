from toolbelt.logging_setup import setup_logging
from toolbelt.config import load_config
from toolbelt.health import check_url
import logging
from toolbelt.package import make_tarball, upload_artifact
from toolbelt.aws import make_session

import click
import requests
import json
from toolbelt.aws import s3_sync as s3_sync_helper
import os






setup_logging()
log = logging.getLogger("cli")

@click.group()
def cli():
    """py-devops-ai CLI"""
    log.info("CLI started")



@cli.command()
@click.option("--env", type=click.Choice(["dev", "staging", "prod"]), help="Environment to check")
@click.option("--path", default="/health", help="Path to check (default=/health)")
@click.option("--url", default=None, help="Full URL override")
def health(env, path, url):
    """Health check endpoint (environment-aware)."""
    log.info("Running health ping")

    if url:
        final_url = url
    else:
        cfg = load_config()
        host = cfg["envs"][env].get("ec2_host")
        if not host:
            log.error(f"No ec2_host configured for env={env}")
            raise SystemExit(1)
        final_url = f"http://{host}{path}"

    result = check_url(final_url)
    click.echo(json.dumps(result))

    if not result["ok"]:
        raise SystemExit(1)


def config_show(env):
    """Show resolved config for an environment."""
    cfg = load_config()
    click.echo(json.dumps(cfg["envs"][env], indent=2))



@cli.group()
def s3():
    """S3 commands"""
    pass


@s3.command("sync")
@click.option("--env", type=click.Choice(["dev", "staging", "prod"]), required=True)
@click.option("--dir", "dir_path", required=True, help="Local directory to upload")
@click.option("--prefix", default="", help="S3 key prefix (e.g., 'site/')")


def s3_sync_cmd(env, dir_path, prefix):
    """Upload a local directory to the environment's S3 bucket."""
    log.info("starting s3 sync")

    # 1) load config
    cfg = load_config()

    # 2) resolve bucket for this env
    bucket = cfg["envs"][env]["s3_bucket"]
    if not bucket:
        log.error(f"no s3_bucket configured for env={env}")
        raise SystemExit(1)

    # 3) validate dir
    if not os.path.isdir(dir_path):
        log.error(f"directory not found: {dir_path}")
        raise SystemExit(1)

    log.info(f"s3 sync env={env} bucket={bucket} dir={dir_path} prefix={prefix}")

    # 4) call helper
    summary = s3_sync_helper(
        dir_path=dir_path,
        bucket=bucket,
        prefix=prefix,
        profile=cfg["aws"]["profile"],
        region=cfg["aws"]["region"],
    )

    # 5) print JSON summary
    click.echo(json.dumps(summary))

    # 6) exit code rules
    if summary.get("error") or summary.get("failed", 0) > 0:
        raise SystemExit(1)


@cli.group()
def pkg():
    """Packaging commands"""
    pass


@pkg.command("create")
@click.option("--env", type=click.Choice(["dev", "staging", "prod"]), required=True)
@click.option("--src", "src_dir", required=True, help="Source app directory to package")
@click.option("--tag", required=True, help="Version tag for this build (e.g., v1 or a git SHA)")
def pkg_create(env, src_dir, tag):
    """Create a tar.gz from --src and upload it + manifest to S3."""
    log.info("starting package create")

    cfg = load_config()
    envcfg = cfg["envs"][env]
    bucket = envcfg["s3_bucket"]
    prefix = envcfg["artifacts_prefix"]

    if not bucket or not prefix:
        log.error("s3_bucket or artifacts_prefix missing in config for env=%s", env)
        raise SystemExit(1)

    if not os.path.isdir(src_dir):
        log.error("source directory not found: %s", src_dir)
        raise SystemExit(1)

    out_dir = "./out"
    os.makedirs(out_dir, exist_ok=True)

    # build tarball
    tar_info = make_tarball(src_dir, out_dir, tag)

    # upload tar + manifest to S3
    session = make_session(cfg["aws"]["profile"], cfg["aws"]["region"])
    art = upload_artifact(session, bucket, prefix, tag, tar_info["path"], tar_info["sha256"])

    # print CI-friendly JSON
    result = {
        "bucket": bucket,
        "prefix": prefix,
        "tag": tag,
        **tar_info,
        **art,
    }
    click.echo(json.dumps(result))



@cli.group()
def deploy():
    """Deployment commands"""
    pass

@deploy.command("ec2")
@click.option("--env", type=click.Choice(["dev","staging","prod"]), required=True)
@click.option("--tag", required=True)
def deploy_ec2(env, tag):
    cfg = load_config()
    envcfg = cfg["envs"][env]
    d = envcfg["deploy"]

    from toolbelt.aws import make_session
    from toolbelt.aws_ec2 import deploy_from_s3

    session = make_session(cfg["aws"]["profile"], cfg["aws"]["region"])
    res = deploy_from_s3(
        session,
        instance_id=d["instance_id"],
        bucket=envcfg["s3_bucket"],
        prefix=envcfg["artifacts_prefix"],
        tag=tag,
        mode=d["mode"],
        container_name=d["container_name"],
        host_port=int(d["host_port"]),
        container_port=int(d["container_port"]),
    )
    click.echo(json.dumps(res))
    if res.get("status") != "Success":
        raise SystemExit(1)


# toolbelt/cli.py
from toolbelt.aws_ec2 import docker_logs

@cli.group()
def logs():
    """Logs commands"""
    pass

@logs.command("ec2")
@click.option("--env", type=click.Choice(["dev", "staging", "prod"]), required=True)
@click.option("--container", default="pydevops", help="Docker container name")
@click.option("--tail", default=200, type=int, help="Number of lines to fetch")
@click.option("--since", default="30m", help="Duration (e.g., 10m, 1h)")
def logs_ec2(env, container, tail, since):
    """Fetch docker logs from the EC2 instance via SSM."""
    cfg = load_config()
    iid = cfg["envs"][env]["deploy"]["instance_id"]

    session = make_session(cfg["aws"]["profile"], cfg["aws"]["region"])
    res = docker_logs(session,
                      instance_id=iid,
                      container=container,
                      tail=tail,
                      since=since)

    # Show just the logs (stdout) in the terminal; still print JSON on failure.
    if res.get("status") == "Success":
        click.echo(res.get("stdout_tail", ""))
    else:
        click.echo(json.dumps(res))



from toolbelt.llm import generate

@cli.group()
def ai():
    """AI related commands"""
    pass

@ai.command("ask")
@click.option("--prompt", required=True, help="Prompt to send to AI model")
def ai_ask(prompt):
    """Send a prompt to the AI model and return the response."""
    log.info(f"AI ask: {prompt}")
    answer = generate(prompt)
    click.echo(answer)


# --- AI: risk ---
from toolbelt.ai_risk import score_risk

@ai.command("risk")
@click.option("--env", default="staging", type=click.Choice(["dev","staging","prod"]))
@click.option("--ref", default="main..HEAD", help="git ref range, e.g., main..HEAD")
def ai_risk_cmd(env, ref):
    """Analyze git diff for risk (security, reliability)."""
    res = score_risk(ref=ref, env=env)  # expects a dict
    click.echo(json.dumps(res, indent=2))
    # Optional: fail CI on high risk
    if res.get("risk_level", "").lower() == "high":
        raise SystemExit(2)

# --- AI: verify ---
from toolbelt.verify import verify_env

@ai.command("verify")
@click.option("--env", required=True, type=click.Choice(["dev","staging","prod"]))
@click.option("--url", "urls", multiple=True, help="Override URLs (repeatable)")
def ai_verify_cmd(env, urls):
    """Hit health endpoints and ask AI to judge pass/fail."""
    res = verify_env(env=env, urls=list(urls) if urls else None)  # expects dict
    click.echo(json.dumps(res, indent=2))
    if not res.get("ok", False):
        raise SystemExit(3)
