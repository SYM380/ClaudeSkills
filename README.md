# UIDesignSkillsStudy

AI にUIを作らせるときの、デザインのためのスキル集です。

| スキル | 役割 | 使う範囲 |
|---|---|---|
| [ui-subtraction](skills/ui-subtraction/SKILL.md) | 何を見せて何を削るか、動きをどこで使うか。補足を足す前に「削れないか・後回しにできないか・形や操作への反応で伝えられないか」を順に検討する | すべてのプロジェクト共通 |
| [design-system-from-site](skills/design-system-from-site/SKILL.md) | 参考サイトやコードから見た目と動きの決まりを取り出してデザインシステムにまとめ、部品をトレースし、元にない部分を同じ考え方で補う | プロジェクトごと |

見た目（書体・色・形・動きの値）はプロジェクトごとのデザインシステムで決め、`ui-subtraction` はその範囲の中で情報の絞り方だけを決めます。

## 入れ方

### Claude（claude.ai・デスクトップ・スマホのアプリ）
1. `skills/` の中のスキルのフォルダを、フォルダごと ZIP にする（例: `ui-subtraction.zip` の中に `ui-subtraction/SKILL.md`）。
2. Claude の設定のスキルの画面から、ZIP をアップロードする。

同じアカウントでサインインした Claude Code にも同期されます。

### Claude Code
```
/plugin marketplace add SYM380/UIDesignSkillsStudy
/plugin install ui-design-skills@ui-design-skills-study
```
または、スキルのフォルダを `~/.claude/skills/`（自分のすべてのプロジェクト）か、プロジェクトの `.claude/skills/` にコピーします。

### ほかのエージェント（Codex、Cursor など）
```
npx skills add SYM380/UIDesignSkillsStudy
```

## 更新するとき

このリポジトリを正本にします。スキルを直したら、ここにコミットしてから、各環境に入れ直してください（Claude の設定のスキルは、ZIP をアップロードし直します）。
