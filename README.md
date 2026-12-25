# noscore-zh-patch

NosCore 繁體中文（CP950）編解碼、單人/便利性魔改補丁、自訂商店 SQL、GM 指令與物品速查表，以及純唯讀本地 Web GM 查表工具。

> 基於上游 NosCore commit `76d450b`。本倉庫**不包含**任何遊戲客戶端本體、`.NOS` 封包、真實密碼、連線資訊、內網 IP、帳號資料或完整資料庫匯出。

## 目錄結構
- `patches/noscore-zh-mod.patch`：源碼統一補丁（CP950 編解碼、單人副本/Act4、倍率、`$GodMode`/`$Heal`/`$Hide`/`$Act4Raid` 等新指令，不含設定檔）
- `config/world.yml.example`：已脫敏的 `world.yml` 範例（保留倍率與 `Act4Ship` 週期設定）
- `sql/i18n_zh_live.sql`：資料庫繁體中文 I18N 詞條（`I18NNpcMonsterTalk` / `I18NQuest`）
- `sql/insert_custom_shops_8.sql`：8 間自訂測試商店 SQL
- `sql/update_item_prices_shops_201_208.sql`：自訂商店物品價格調整 SQL
- `docs/gm_commands.md`：基於 `CommandPackets` 核對的 47 條 GM 指令手冊
- `docs/items_zh.md`：物品 VNum 繁體中文對照表
- `gm-tool/`：零外部依賴、純唯讀的 Python 3 Web GM 查表與指令生成工具

## 快速使用

### 1. 套用源碼補丁
```bash
git checkout 76d450b
git apply /path/to/noscore-zh-patch/patches/noscore-zh-mod.patch
```

### 2. 套用設定與 SQL
將 `config/world.yml.example` 複製為 `configuration/world.yml`，並以環境變數填入 `MASTER_PASSWORD`、`DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD`、`HOST`。
確認資料庫備份後，按需執行 `sql/` 內 SQL 腳本。

### 3. 啟動純唯讀 GM 查表工具（Python 3 標準庫 + `psql`）
```bash
export PGHOST=127.0.0.1
export PGPORT=5432
export PGDATABASE=noscore
export PGUSER=postgres
export PGPASSWORD="your_password"
export HK_LANG_DIR="/path/to/NSlangData"
export NOSCORE_CMD_DIR="/path/to/NosCore/src/NosCore.Data/CommandPackets"
./gm-tool/start.sh
```
預設僅監聽 `127.0.0.1:8088`，可透過 `GM_TOOL_HOST` / `GM_TOOL_PORT` 調整。停止執行 `./gm-tool/stop.sh`。
