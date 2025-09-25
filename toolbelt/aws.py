import os
import mimetypes
import logging
import boto3
from botocore.exceptions import ClientError

log = logging.getLogger("aws")

def make_session(profile, region):
    session = boto3.Session(profile_name=profile, region_name=region)
    return session

def build_key(root_dir, file_path, prefix=""):
    abs_root = os.path.abspath(root_dir)
    abs_file = os.path.abspath(file_path)

    if not abs_file.startswith(abs_root):
        raise ValueError(f"File {file_path} is not under root {root_dir}")

    # compute relative path
    rel_path = os.path.relpath(abs_file, abs_root)

    # normalize to POSIX slashes for S3
    rel_path = rel_path.replace(os.sep, "/")

    # apply prefix if provided
    if prefix:
        prefix = prefix.rstrip("/") + "/"   # ensure single trailing slash
        return f"{prefix}{rel_path}"
    else:
        return rel_path


def guess_content_type(file_path):
    content_type, _ = mimetypes.guess_type(file_path)
    if content_type is None:
        content_type = "application/octet-stream"
    return content_type


def s3_sync(dir_path, bucket, prefix="", profile=None, region=None):
    session = make_session(profile, region)
    s3 = session.resource("s3")
    bucket_obj = s3.Bucket(bucket)

    dir_path = os.path.abspath(dir_path)
    if not os.path.isdir(dir_path):
        return {"error": "dir_not_found", "dir": dir_path, "bucket": bucket, "prefix": prefix}

    uploaded = 0
    failed = 0
    files = []

    for root, dirs, file_names in os.walk(dir_path):
        for filename in file_names:
            file_path = os.path.join(root, filename)
            key = build_key(dir_path, file_path, prefix)
            content_type = guess_content_type(file_path)

            log.info(f"Uploading {file_path} to s3://{bucket}/{key} ({content_type})")

            try:
                bucket_obj.upload_file(
                    Filename=file_path,
                    Key=key,
                    ExtraArgs={"ContentType": content_type}
                )
                uploaded += 1
                files.append(key)
            except ClientError as e:
                failed += 1
                log.error(f"Failed to upload {file_path} to S3: {e}")
                continue

    summary = {
        "bucket": bucket,
        "prefix": prefix,
        "uploaded": uploaded,
        "failed": failed,
        "files": files
    }
    log.info(f"Sync complete: {uploaded} uploaded, {failed} failed")
    return summary



