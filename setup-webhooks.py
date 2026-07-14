#!/usr/bin/env python3
"""
GitLab MR 리뷰봇 웹훅 일괄 등록 스크립트.

교육생 레포가 하나의 GitLab 그룹 아래 있으면 --group-id 로,
각자 개인 네임스페이스에 흩어져 있으면 --project-ids 로 한 번에 웹훅을 등록/갱신한다.
이미 같은 URL의 웹훅이 있으면 새로 만들지 않고 설정만 갱신한다 (중복 등록 방지).

사용법 예시:
  GITLAB_TOKEN=xxxx python3 setup-webhooks.py \\
    --gitlab-url https://gitlab.com \\
    --webhook-url https://t1531.p.ssafy.io/n8n/webhook/gitlab-mr-review \\
    --secret-token <n8n Filter & Prepare 노드의 webhookSecret과 동일한 값> \\
    --group-id 123

  GITLAB_TOKEN=xxxx python3 setup-webhooks.py \\
    --gitlab-url https://gitlab.com \\
    --webhook-url https://t1531.p.ssafy.io/n8n/webhook/gitlab-mr-review \\
    --secret-token <webhookSecret 값> \\
    --project-ids 101,102,103

GITLAB_TOKEN 은 group-id 사용 시 해당 그룹의 Reporter 이상 권한 + api scope,
project-ids 사용 시 각 프로젝트의 Maintainer 이상 권한 + api scope 토큰이어야 한다
(웹훅 등록은 Maintainer 권한이 필요함).
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request


def api_request(gitlab_url, token, method, path, body=None):
    url = f"{gitlab_url}/api/v4{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("PRIVATE-TOKEN", token)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path} -> HTTP {e.code}: {e.read().decode('utf-8', 'ignore')}")


def get_all_pages(gitlab_url, token, path):
    results = []
    page = 1
    while True:
        sep = "&" if "?" in path else "?"
        chunk = api_request(gitlab_url, token, "GET", f"{path}{sep}per_page=100&page={page}")
        if not chunk:
            break
        results.extend(chunk)
        if len(chunk) < 100:
            break
        page += 1
    return results


def get_group_project_ids(gitlab_url, token, group_id):
    projects = get_all_pages(
        gitlab_url, token, f"/groups/{group_id}/projects?include_subgroups=true&archived=false"
    )
    return [(p["id"], p["path_with_namespace"]) for p in projects]


def upsert_webhook(gitlab_url, token, project_id, webhook_url, secret_token):
    existing = get_all_pages(gitlab_url, token, f"/projects/{project_id}/hooks")
    payload = {
        "url": webhook_url,
        "token": secret_token,
        "merge_requests_events": True,
        "note_events": True,
        "enable_ssl_verification": True,
    }
    match = next((h for h in existing if h.get("url") == webhook_url), None)
    if match:
        api_request(gitlab_url, token, "PUT", f"/projects/{project_id}/hooks/{match['id']}", payload)
        return "updated"
    api_request(gitlab_url, token, "POST", f"/projects/{project_id}/hooks", payload)
    return "created"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gitlab-url", required=True, help="예: https://gitlab.com")
    parser.add_argument("--webhook-url", required=True, help="n8n GitLab Webhook 노드의 Production URL")
    parser.add_argument("--secret-token", required=True, help="Filter & Prepare 노드의 webhookSecret과 동일한 값")
    parser.add_argument("--group-id", help="그룹 ID (하위 프로젝트 전체에 자동 등록)")
    parser.add_argument("--project-ids", help="쉼표로 구분된 프로젝트 ID 목록 (그룹이 없을 때 사용)")
    args = parser.parse_args()

    token = os.environ.get("GITLAB_TOKEN")
    if not token:
        print("GITLAB_TOKEN 환경변수를 설정하세요.", file=sys.stderr)
        sys.exit(1)

    if not args.group_id and not args.project_ids:
        print("--group-id 또는 --project-ids 중 하나는 지정해야 합니다.", file=sys.stderr)
        sys.exit(1)

    targets = []
    if args.group_id:
        targets = get_group_project_ids(args.gitlab_url, token, args.group_id)
    else:
        for pid in args.project_ids.split(","):
            pid = pid.strip()
            if pid:
                targets.append((pid, pid))

    if not targets:
        print("등록 대상 프로젝트를 찾지 못했습니다.", file=sys.stderr)
        sys.exit(1)

    print(f"{len(targets)}개 프로젝트에 웹훅을 등록/갱신합니다...\n")
    ok, fail = 0, 0
    for project_id, name in targets:
        try:
            result = upsert_webhook(args.gitlab_url, token, project_id, args.webhook_url, args.secret_token)
            print(f"  [OK]   {name} ({project_id}) -> {result}")
            ok += 1
        except Exception as e:
            print(f"  [FAIL] {name} ({project_id}) -> {e}")
            fail += 1

    print(f"\n완료: 성공 {ok}건, 실패 {fail}건")


if __name__ == "__main__":
    main()
