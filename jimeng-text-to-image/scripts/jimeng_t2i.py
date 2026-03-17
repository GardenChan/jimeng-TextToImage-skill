#!/usr/bin/env python3
"""
即梦文生图 3.1 API 脚本

支持三种操作模式:
  - submit:   提交生图任务，返回 task_id
  - query:    查询任务结果，保存图片到本地
  - generate: 一键完成提交+查询+保存的完整流程

依赖: pip install requests

环境变量:
  - VOLC_ACCESSKEY: 火山引擎 Access Key ID
  - VOLC_SECRETKEY: 火山引擎 Secret Access Key
"""

import argparse
import base64
import datetime
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.parse

try:
    import requests
except ImportError:
    print("错误: 缺少 requests 库，请运行 pip install requests 安装")
    sys.exit(1)


# ─── 火山引擎 V4 签名 ───────────────────────────────────────────────────────

SERVICE = "cv"
REGION = "cn-north-1"
HOST = "visual.volcengineapi.com"
ENDPOINT = f"https://{HOST}"


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _sha256_hex(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _get_signing_key(secret_key: str, date_stamp: str) -> bytes:
    k_date = _hmac_sha256(secret_key.encode("utf-8"), date_stamp)
    k_region = _hmac_sha256(k_date, REGION)
    k_service = _hmac_sha256(k_region, SERVICE)
    k_signing = _hmac_sha256(k_service, "request")
    return k_signing


def _build_signed_headers(
    access_key: str,
    secret_key: str,
    action: str,
    version: str,
    body: str,
) -> dict:
    """构造带有 V4 签名的请求头"""
    now = datetime.datetime.utcnow()
    date_stamp = now.strftime("%Y%m%d")
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")

    # 查询参数
    query_params = {
        "Action": action,
        "Version": version,
    }
    canonical_querystring = urllib.parse.urlencode(sorted(query_params.items()))

    # 请求头
    headers = {
        "Content-Type": "application/json",
        "Host": HOST,
        "X-Date": amz_date,
    }
    signed_headers_str = "content-type;host;x-date"
    canonical_headers = (
        f"content-type:{headers['Content-Type']}\n"
        f"host:{headers['Host']}\n"
        f"x-date:{headers['X-Date']}\n"
    )

    # 规范请求
    payload_hash = _sha256_hex(body)
    canonical_request = (
        f"POST\n"
        f"/\n"
        f"{canonical_querystring}\n"
        f"{canonical_headers}\n"
        f"{signed_headers_str}\n"
        f"{payload_hash}"
    )

    # 待签字符串
    credential_scope = f"{date_stamp}/{REGION}/{SERVICE}/request"
    string_to_sign = (
        f"HMAC-SHA256\n"
        f"{amz_date}\n"
        f"{credential_scope}\n"
        f"{_sha256_hex(canonical_request)}"
    )

    # 签名
    signing_key = _get_signing_key(secret_key, date_stamp)
    signature = hmac.new(
        signing_key, string_to_sign.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    # Authorization
    headers["Authorization"] = (
        f"HMAC-SHA256 "
        f"Credential={access_key}/{credential_scope}, "
        f"SignedHeaders={signed_headers_str}, "
        f"Signature={signature}"
    )

    return headers, canonical_querystring


# ─── API 调用函数 ─────────────────────────────────────────────────────────────


def _call_api(action: str, body: dict) -> dict:
    """通用 API 调用"""
    ak = os.environ.get("VOLC_ACCESSKEY")
    sk = os.environ.get("VOLC_SECRETKEY")

    if not ak or not sk:
        print("错误: 未设置环境变量 VOLC_ACCESSKEY 和 VOLC_SECRETKEY")
        print("请执行:")
        print("  export VOLC_ACCESSKEY='your-access-key-id'")
        print("  export VOLC_SECRETKEY='your-secret-access-key'")
        sys.exit(1)

    body_str = json.dumps(body)
    headers, qs = _build_signed_headers(ak, sk, action, "2022-08-31", body_str)

    url = f"{ENDPOINT}?{qs}"
    resp = requests.post(url, headers=headers, data=body_str, timeout=30)

    try:
        result = resp.json()
    except Exception:
        print(f"错误: 无法解析响应 (HTTP {resp.status_code})")
        print(resp.text[:500])
        sys.exit(1)

    return result


def submit_task(
    prompt: str,
    width: int = None,
    height: int = None,
    seed: int = -1,
    use_pre_llm: bool = True,
) -> str:
    """提交生图任务，返回 task_id"""
    body = {
        "req_key": "jimeng_t2i_v31",
        "prompt": prompt,
        "seed": seed,
        "use_pre_llm": use_pre_llm,
    }
    if width and height:
        body["width"] = width
        body["height"] = height

    print(f"📝 提交生图任务...")
    print(f"   提示词: {prompt}")
    if width and height:
        print(f"   尺寸: {width}x{height}")
    print(f"   种子: {seed}")
    print(f"   文本扩写: {'开启' if use_pre_llm else '关闭'}")

    result = _call_api("CVSync2AsyncSubmitTask", body)

    if result.get("code") != 10000:
        print(f"❌ 提交失败: [{result.get('code')}] {result.get('message')}")
        print(f"   Request ID: {result.get('request_id')}")
        sys.exit(1)

    task_id = result["data"]["task_id"]
    print(f"✅ 任务已提交，task_id: {task_id}")
    return task_id


def query_task(
    task_id: str,
    return_url: bool = True,
    add_logo: bool = False,
    logo_position: int = 0,
    logo_language: int = 0,
) -> dict:
    """查询任务结果"""
    req_json_obj = {"return_url": return_url}
    if add_logo:
        req_json_obj["logo_info"] = {
            "add_logo": True,
            "position": logo_position,
            "language": logo_language,
            "opacity": 1,
        }

    body = {
        "req_key": "jimeng_t2i_v31",
        "task_id": task_id,
        "req_json": json.dumps(req_json_obj),
    }

    result = _call_api("CVSync2AsyncGetResult", body)
    return result


def poll_and_save(
    task_id: str,
    output_dir: str,
    return_url: bool = True,
    add_logo: bool = False,
    logo_position: int = 0,
    logo_language: int = 0,
    max_retries: int = 30,
    retry_interval: int = 3,
) -> list:
    """轮询任务状态并保存图片"""
    os.makedirs(output_dir, exist_ok=True)

    for attempt in range(1, max_retries + 1):
        print(f"🔄 查询任务状态 (第 {attempt}/{max_retries} 次)...")
        result = query_task(task_id, return_url, add_logo, logo_position, logo_language)

        code = result.get("code")
        data = result.get("data")

        if code != 10000:
            # 非成功状态码 - 如果 data 为 None 说明失败
            if data is None:
                print(f"❌ 任务失败: [{code}] {result.get('message')}")
                print(f"   Request ID: {result.get('request_id')}")
                sys.exit(1)

        if data:
            status = data.get("status", "")
            print(f"   状态: {status}")

            if status == "done":
                saved_files = []
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

                # 优先保存 URL 模式
                image_urls = data.get("image_urls") or []
                base64_list = data.get("binary_data_base64") or []

                if image_urls:
                    for i, url in enumerate(image_urls):
                        filename = f"jimeng_{timestamp}_{i}.jpeg"
                        filepath = os.path.join(output_dir, filename)
                        print(f"📥 下载图片: {url[:80]}...")
                        img_resp = requests.get(url, timeout=60)
                        with open(filepath, "wb") as f:
                            f.write(img_resp.content)
                        print(f"✅ 已保存: {filepath}")
                        saved_files.append(filepath)
                elif base64_list:
                    for i, b64_str in enumerate(base64_list):
                        filename = f"jimeng_{timestamp}_{i}.png"
                        filepath = os.path.join(output_dir, filename)
                        img_data = base64.b64decode(b64_str)
                        with open(filepath, "wb") as f:
                            f.write(img_data)
                        print(f"✅ 已保存: {filepath}")
                        saved_files.append(filepath)
                else:
                    print("⚠️  任务完成但未返回图片数据")

                return saved_files

            elif status in ("in_queue", "generating"):
                if attempt < max_retries:
                    print(f"   等待 {retry_interval} 秒后重试...")
                    time.sleep(retry_interval)
                continue

            elif status == "not_found":
                print("❌ 任务未找到，可能已过期（12小时）")
                sys.exit(1)

            elif status == "expired":
                print("❌ 任务已过期，请重新提交")
                sys.exit(1)

            else:
                print(f"⚠️  未知状态: {status}")
                if attempt < max_retries:
                    time.sleep(retry_interval)
                continue

    print(f"❌ 轮询超时（已尝试 {max_retries} 次）")
    sys.exit(1)


# ─── 配置文件 ─────────────────────────────────────────────────────────────────


def _load_config() -> dict:
    """加载 .jimeng-config.json 配置"""
    # 尝试从当前工作目录查找配置
    config_path = os.path.join(os.getcwd(), ".jimeng-config.json")
    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            return json.load(f)
    return {
        "output_dir": "generated-images",
        "default_width": 1328,
        "default_height": 1328,
    }


# ─── CLI ──────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="即梦文生图 3.1 API 命令行工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 提交任务
  python jimeng_t2i.py submit --prompt "一只可爱的猫咪"

  # 查询任务
  python jimeng_t2i.py query --task-id "7392616336519610409"

  # 一键生图
  python jimeng_t2i.py generate --prompt "赛博朋克城市" --width 1664 --height 936
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="操作命令")

    # submit 子命令
    submit_parser = subparsers.add_parser("submit", help="提交生图任务")
    submit_parser.add_argument("--prompt", required=True, help="生图提示词")
    submit_parser.add_argument("--width", type=int, default=None, help="图片宽度")
    submit_parser.add_argument("--height", type=int, default=None, help="图片高度")
    submit_parser.add_argument("--seed", type=int, default=-1, help="随机种子 (默认 -1)")
    submit_parser.add_argument(
        "--no-pre-llm", action="store_true", help="关闭文本扩写"
    )

    # query 子命令
    query_parser = subparsers.add_parser("query", help="查询任务结果并保存图片")
    query_parser.add_argument("--task-id", required=True, help="任务 ID")
    query_parser.add_argument("--output-dir", default=None, help="图片保存目录")
    query_parser.add_argument(
        "--return-url", action="store_true", default=True, help="以 URL 形式返回图片"
    )
    query_parser.add_argument("--add-logo", action="store_true", help="添加水印")
    query_parser.add_argument(
        "--logo-position", type=int, default=0, choices=[0, 1, 2, 3],
        help="水印位置: 0=右下, 1=左下, 2=左上, 3=右上"
    )
    query_parser.add_argument(
        "--logo-language", type=int, default=0, choices=[0, 1],
        help="水印语言: 0=中文, 1=英文"
    )
    query_parser.add_argument(
        "--max-retries", type=int, default=30, help="最大轮询次数 (默认 30)"
    )
    query_parser.add_argument(
        "--retry-interval", type=int, default=3, help="轮询间隔秒数 (默认 3)"
    )

    # generate 子命令 (一键生图)
    gen_parser = subparsers.add_parser("generate", help="一键完成提交+查询+保存")
    gen_parser.add_argument("--prompt", required=True, help="生图提示词")
    gen_parser.add_argument("--width", type=int, default=None, help="图片宽度")
    gen_parser.add_argument("--height", type=int, default=None, help="图片高度")
    gen_parser.add_argument("--seed", type=int, default=-1, help="随机种子 (默认 -1)")
    gen_parser.add_argument(
        "--no-pre-llm", action="store_true", help="关闭文本扩写"
    )
    gen_parser.add_argument("--output-dir", default=None, help="图片保存目录")
    gen_parser.add_argument("--add-logo", action="store_true", help="添加水印")
    gen_parser.add_argument(
        "--logo-position", type=int, default=0, choices=[0, 1, 2, 3],
        help="水印位置: 0=右下, 1=左下, 2=左上, 3=右上"
    )
    gen_parser.add_argument(
        "--logo-language", type=int, default=0, choices=[0, 1],
        help="水印语言: 0=中文, 1=英文"
    )
    gen_parser.add_argument(
        "--max-retries", type=int, default=30, help="最大轮询次数 (默认 30)"
    )
    gen_parser.add_argument(
        "--retry-interval", type=int, default=3, help="轮询间隔秒数 (默认 3)"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    config = _load_config()

    if args.command == "submit":
        use_pre_llm = not args.no_pre_llm
        width = args.width or config.get("default_width")
        height = args.height or config.get("default_height")
        task_id = submit_task(args.prompt, width, height, args.seed, use_pre_llm)
        # 输出 JSON 方便脚本解析
        print(json.dumps({"task_id": task_id}))

    elif args.command == "query":
        output_dir = args.output_dir or config.get("output_dir", "generated-images")
        saved = poll_and_save(
            task_id=args.task_id,
            output_dir=output_dir,
            return_url=args.return_url,
            add_logo=args.add_logo,
            logo_position=args.logo_position,
            logo_language=args.logo_language,
            max_retries=args.max_retries,
            retry_interval=args.retry_interval,
        )
        print(json.dumps({"saved_files": saved}))

    elif args.command == "generate":
        use_pre_llm = not args.no_pre_llm
        width = args.width or config.get("default_width")
        height = args.height or config.get("default_height")
        output_dir = args.output_dir or config.get("output_dir", "generated-images")

        # Step 1: 提交任务
        task_id = submit_task(args.prompt, width, height, args.seed, use_pre_llm)

        # Step 2: 等待一小段时间再开始轮询
        print(f"\n⏳ 等待 2 秒后开始查询结果...")
        time.sleep(2)

        # Step 3: 轮询并保存
        saved = poll_and_save(
            task_id=task_id,
            output_dir=output_dir,
            return_url=True,
            add_logo=args.add_logo,
            logo_position=args.logo_position,
            logo_language=args.logo_language,
            max_retries=args.max_retries,
            retry_interval=args.retry_interval,
        )

        print(f"\n🎉 生图完成！共保存 {len(saved)} 张图片:")
        for f in saved:
            print(f"   📁 {f}")
        print(json.dumps({"task_id": task_id, "saved_files": saved}))


if __name__ == "__main__":
    main()
