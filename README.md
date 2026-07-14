<div align="center">

# 🤖 GitLab MR 코드 리뷰 봇

### n8n 기반 AI Agent로 교육생 MR을 자동 리뷰합니다

[![n8n](https://img.shields.io/badge/n8n-EA4B71?style=for-the-badge&logo=n8n&logoColor=white)](https://n8n.io)
[![Groq](https://img.shields.io/badge/Groq-F55036?style=for-the-badge&logo=groq&logoColor=white)](https://groq.com)
[![Redis](https://img.shields.io/badge/Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white)](https://redis.io)
[![GitLab](https://img.shields.io/badge/GitLab-FC6D26?style=for-the-badge&logo=gitlab&logoColor=white)](https://gitlab.com)
[![Mattermost](https://img.shields.io/badge/Mattermost-0058CC?style=for-the-badge&logo=mattermost&logoColor=white)](https://mattermost.com)

</div>

<br>

MR이 열리거나 MR 댓글에 `/review`가 달리면 diff를 가져와 **AI Agent(Groq 모델 + Redis 메모리)** 로 리뷰하고, 결과를 MR 코멘트로 남기고 Mattermost로도 알려주는 n8n 워크플로우입니다.

<br>

## 💡 왜 만들었나

> SSAFY 15기 코치로 활동하면서, 교육생들이 올리는 MR을 매번 직접 확인하고 코멘트를 남기는 데 시간이 많이 들었습니다.
> 리뷰가 늦어지면 교육생 입장에서도 피드백을 받기까지 기다려야 하고, 사소한 실수까지 코치가 일일이 짚어주기엔 인원 대비 시간이 부족했습니다.

그래서 **MR이 열리면 자동으로 1차 리뷰를 남기고**, 필요할 때 `/review` 댓글로 재리뷰를 요청할 수 있는 봇을 만들었습니다. 반복적인 기본 리뷰는 봇에게 맡기고, 코치는 더 중요한 설계·구조적인 피드백에 집중할 수 있도록 하는 것이 목표입니다.

<br>

## 🛠️ 기술 스택

| 분류 | 기술 | 역할 |
|:---|:---|:---|
| 워크플로우 자동화 | **n8n** | Webhook 수신, GitLab/Mattermost API 연동, AI Agent 오케스트레이션 |
| LLM | **Groq** (Llama 3.3 70B Versatile) | MR diff를 분석해 리뷰 코멘트 생성 |
| 메모리 | **Redis** | MR(projectId + iid)별 리뷰 대화 히스토리 저장 |
| 형상관리 | **GitLab API** | MR diff 조회 및 리뷰 코멘트 등록 |
| 알림 | **Mattermost** (Incoming Webhook) | 리뷰 완료 알림 발송 |

<br>

## 🔄 동작 흐름

```mermaid
flowchart TD
    A["🦊 GitLab<br/>그룹 웹훅: Merge request events + Comments"] --> B["🔗 n8n Webhook 수신"]
    B --> C["🔐 시크릿 토큰 검증 + 트리거 판별<br/><sub>MR &quot;open&quot; 또는 댓글 &quot;/review&quot;</sub>"]
    C --> D["📄 GitLab API: MR diff 조회"]
    D --> E["✏️ 리뷰 요청 프롬프트 생성<br/><sub>diff 12,000자 초과 시 자르기</sub>"]
    E --> F{"🧠 AI Agent 실행"}
    F --> G["⚡ Groq Chat Model<br/><sub>llama-3.3-70b-versatile — 실제 리뷰 생성</sub>"]
    F --> H["💾 Redis Chat Memory<br/><sub>같은 MR의 이전 리뷰 대화 자동 기억/누적</sub>"]
    G --> I["💬 GitLab API: MR에 리뷰 코멘트 등록"]
    H --> I
    I --> J["📢 Mattermost: 리뷰 완료 알림 전송"]
```

기존에는 Redis 조회/저장과 "이전 리뷰 내용"을 프롬프트에 수동으로 끼워넣는 로직을 Code 노드로 직접 짰지만, 이번 버전은 n8n의 **AI Agent 노드**가 Groq(Chat Model)와 Redis(Memory)를 서브노드로 연결해 대화 히스토리 관리를 자동으로 처리합니다.

<br>

## ✅ 사전 준비물

- [ ] n8n 인스턴스 (self-hosted 권장 — Code 노드 자유롭게 사용 가능, AI Agent/Groq Chat Model/Redis Chat Memory 노드가 기본 포함되어 있어야 함)
- [ ] 교육생 레포 10개가 속한 **GitLab 그룹**에 대한 관리 권한 (그룹 웹훅 1개로 전체 레포 커버)
- [ ] Groq API 키 (https://console.groq.com — 무료 가입)
- [ ] Redis (n8n과 같은 docker 네트워크에서 접근 가능해야 함)
- [ ] Mattermost Incoming Webhook URL

<br>

## 🚀 설치 순서

<details>
<summary><strong>1. Groq API 키 발급</strong></summary>
<br>

console.groq.com 가입 → API Keys → 키 생성.

</details>

<details>
<summary><strong>2. GitLab 그룹 액세스 토큰 발급</strong></summary>
<br>

그룹 페이지 → Settings → Access Tokens → 생성
- Role: **Developer** 이상 (MR 코멘트 작성 권한 필요)
- Scope: `api`

</details>

<details>
<summary><strong>3. 워크플로우 가져오기</strong></summary>
<br>

n8n → Workflows → Import from File → 이 폴더의 `n8n-workflow.json` 선택.

</details>

<details>
<summary><strong>4. Credential 3개 생성</strong></summary>
<br>

n8n → Credentials → New:

| Credential 타입 | 이름 | 값 |
|:---|:---|:---|
| HTTP Header Auth | `GitLab API Token` | Header Name: `PRIVATE-TOKEN` / Header Value: (2번에서 발급한 그룹 토큰) |
| Groq | `Groq` | API Key: (1번에서 발급한 Groq API 키, `Bearer` 접두사 없이 키만 입력) |
| Redis | `Redis` | Host: `redis` (n8n과 같은 docker 네트워크의 Redis 컨테이너 이름) / Port: `6379` / Password: 비워둠 |

가져온 워크플로우에서 `Get MR Diff`, `Post Review Comment` → `GitLab API Token` / `Groq Chat Model` → `Groq` / `Redis Chat Memory` → `Redis` Credential을 각각 지정합니다.

> Mattermost 알림(`Post Mattermost Notification` 노드)은 별도 credential 없이, n8n 컨테이너에 설정된 `MATTERMOST_WEBHOOK_URL` 환경변수를 그대로 사용합니다 (URL 자체가 비밀값이라 워크플로우 파일에는 직접 넣지 않음).

</details>

<details>
<summary><strong>5. 설정값 수정</strong></summary>
<br>

`Filter & Prepare` 노드(Code)를 열어 상단 `CONFIG` 값 수정:

| 항목 | 설명 |
|:---|:---|
| `gitlabUrl` | 자체 호스팅 GitLab이면 해당 주소로 변경 (기본값 `https://gitlab.com`) |
| `webhookSecret` | 임의의 랜덤 문자열로 변경 (7번에서 GitLab 웹훅 설정 시 동일하게 입력) |
| `triggerKeyword` | 재리뷰 요청용 댓글 키워드 (기본값 `/review`) |

리뷰 모델을 바꾸고 싶으면 `Groq Chat Model` 노드의 `model` 값을 변경하면 됩니다 (예: `openai/gpt-oss-120b`, `moonshotai/kimi-k2-instruct-0905` 등 Groq에서 지원하는 모델).

</details>

<details>
<summary><strong>6. 워크플로우 활성화 및 웹훅 URL 확인</strong></summary>
<br>

워크플로우를 Active로 전환 → `GitLab Webhook` 노드 클릭 → Production URL 복사.

</details>

<details>
<summary><strong>7. GitLab 그룹 웹훅 등록</strong></summary>
<br>

그룹 → Settings → Webhooks → Add new webhook
- URL: 6번에서 복사한 n8n 웹훅 URL
- Secret Token: 5번에서 설정한 `webhookSecret`과 동일한 값
- Trigger: **Merge request events** + **Comments** 둘 다 체크 (Comments를 체크해야 `/review` 댓글 트리거가 동작함)
- Add webhook

</details>

<details>
<summary><strong>8. 테스트</strong></summary>
<br>

- 아무 교육생 레포에서 테스트 MR을 열어보고, 10~20초 내로 리뷰 코멘트 + Mattermost 알림이 오는지 확인.
- MR에 `/review` 댓글을 달아서 재리뷰가 정상 동작하는지 확인 (이전 리뷰 내용을 기억하고 언급하는지 리뷰 본문에서 확인 가능).

</details>

<br>

## 📌 참고 / 제한사항

| 항목 | 내용 |
|:---|:---|
| 🔁 재리뷰 트리거 | 자동 리뷰는 MR이 "처음 열릴 때(open)"만 실행되고, 이후에는 MR 댓글에 `/review`(정확히 이 문구만)를 입력해야 재리뷰가 실행됩니다. push마다 자동 재리뷰가 필요하면 `CONFIG.triggerActions`에 `'update'`를 추가할 수 있지만, 매 push마다 코멘트가 달리니 권장하지 않습니다. |
| 🧠 대화 메모리 | `Redis Chat Memory` 노드가 `review:{projectId}:{mrIid}` 세션 키로 최근 5턴(`contextWindowLength`)의 대화를 30일(`sessionTTL`, 초 단위 2592000)간 자동으로 저장/조회합니다. 재리뷰 시 에이전트가 이전 리뷰 지적사항을 자연스럽게 참고합니다. |
| 📏 대용량 diff | `CONFIG.maxDiffChars` (기본 12,000자) 초과 시 잘라서 리뷰합니다. |
| 🏢 그룹 구조가 아닌 경우 | 10개 레포가 하나의 그룹 아래 있지 않다면, 그룹 웹훅 대신 프로젝트 10개 각각에 동일한 웹훅(같은 URL, 같은 Secret Token, 같은 이벤트 체크)을 등록하면 됩니다. |
| 🔮 향후 확장 | 지금은 MR 전체 요약 리뷰만 하지만, 나중에 특정 파일에 라인별 inline 댓글을 다는 기능이 필요하면 AI Agent에 GitLab Discussion API를 호출하는 Tool을 추가로 연결하면 됩니다 (AI Agent 구조라 Tool 확장이 쉬움). |
| 🔒 보안 | 웹훅 URL은 시크릿 토큰 검증이 없으면 누구나 호출해 LLM 비용을 유발할 수 있으므로, `webhookSecret` 설정을 반드시 실제 값으로 바꾸세요. Mattermost webhook URL도 그 자체로 비밀값이므로 워크플로우 파일이나 git에 직접 커밋하지 말고 서버 환경변수로만 관리하세요. |
</content>
</invoke>
