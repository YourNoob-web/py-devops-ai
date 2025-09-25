# toolbelt/package.py
import os, tarfile, hashlib, datetime, json

def make_tarball(src_dir, out_dir, tag):
    os.makedirs(out_dir, exist_ok=True)
    tar_path = os.path.join(out_dir, f"app-{tag}.tar.gz")

    # create tar.gz
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add(src_dir, arcname="app")

    # compute sha256
    sha256 = hashlib.sha256()
    size = 0
    with open(tar_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
            size += len(chunk)

    return {"path": tar_path, "sha256": sha256.hexdigest(), "size": size}

import boto3

def upload_artifact(session, bucket, prefix, tag, tar_path, sha256):
    s3 = session.client("s3")

    tar_key = f"{prefix}/{tag}/app.tar.gz"
    manifest_key = f"{prefix}/{tag}/manifest.json"

    # upload tar
    s3.upload_file(tar_path, bucket, tar_key,
                   ExtraArgs={"ContentType": "application/gzip"})

    # build manifest
    manifest = {
        "tag": tag,
        "sha256": sha256,
        "created_at": datetime.datetime.utcnow().isoformat() + "Z",
        "tar_key": tar_key
    }

    # upload manifest
    s3.put_object(
        Bucket=bucket,
        Key=manifest_key,
        Body=json.dumps(manifest).encode("utf-8"),
        ContentType="application/json"
    )

    return {"tar_key": tar_key, "manifest_key": manifest_key}
