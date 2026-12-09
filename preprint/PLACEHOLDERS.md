# 上传前必须替换（否则不要上传）

| 占位符 | 说明 | 出现位置 |
|---|---|---|
| `[AUTHOR_NAME]` | 作者真实姓名（必填，Zenodo 会公开） | PLACEHOLDERS.md、zenodo_deposit_payload.json、zenodo_metadata.json、docs/cover-letter.md、docs/投稿清单.md |
| `[AFFILIATION]` | 作者单位（必填） | PLACEHOLDERS.md、zenodo_deposit_payload.json、zenodo_metadata.json、docs/cover-letter.md、docs/投稿清单.md |
| `[REPO_URL]` | 代码仓库地址（README 顶部、cover letter、正文声明与 §7.1） | main.md、PLACEHOLDERS.md、README_复现.md、docs/cover-letter.md、docs/投稿清单.md、paper/B线/main.md |
| `[TAG]` | 仓库 tag/commit（预印本与代码版本必须绑定） | main.md、PLACEHOLDERS.md、README_复现.md、docs/cover-letter.md、docs/投稿清单.md、paper/B线/main.md |
| `[PREPRINT_DOI]` | 预印本 DOI（上线后回填到 cover letter 与正文声明） | main.md、PLACEHOLDERS.md、docs/cover-letter.md、docs/投稿清单.md、paper/B线/main.md |
| `[TARGET_VENUE_AND_TRACK]` | 目标刊与栏目（cover letter 必改） | PLACEHOLDERS.md、docs/cover-letter.md、docs/投稿清单.md |
