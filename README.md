# noscore-zh-patch

NosCore 繁體中文（CP950）編解碼、客戶端繁中處理腳本、單人/便利性調整補丁、自訂商店 SQL、GM 指令與物品速查表，以及純唯讀本地 Web GM 查表工具。

> **免責與說明**：基於上游 NosCore commit `76d450b`。本倉庫**不散發**任何遊戲客戶端本體、`.NOS` 封包、原版文本包、真實密碼、連線位址、內網 IP、帳號資料或完整資料庫匯出。所有資源檔需由使用者自行準備。

## 目錄結構

- `patches/noscore-zh-mod.patch`：源碼統一補丁（CP950 封包編解碼、單人副本/Act4、經驗/掉落倍率、`$GodMode` / `$Heal` / `$Hide` / `$Act4Raid` 等指令，不含設定檔）
- `tools/`：客戶端繁中化處理腳本（純 Python 3 標準庫，支援命令列參數與環境變數）
  - `merge_hk_cp950.py`：將港服繁體（CP950）解包文本合併至歐服解包資源，含 `printf` 佔位符校驗與 CP1252 標點清洗
  - `build_conststring_v2.py`：增強版 `conststring.dat` 建置腳本（`<NEW_TYPE>` 佔位符順序恢復 + 36 條精選繁中 UI 覆寫）
  - `patch_client_zh.py`：客戶端可執行檔 CP950 / `MingLiU` / `zh-HK` 補丁腳本（含 PE CheckSum 重算）
- `sql/`：
  - `i18n_zh_live.sql`：資料庫繁體中文 I18N 詞條（`I18NNpcMonsterTalk` / `I18NQuest`）
  - `insert_custom_shops_8.sql`：8 間自訂測試商店 SQL（選用）
  - `update_item_prices_shops_201_208.sql`：自訂商店物品分級價格調整 SQL（選用）
- `config/world.yml.example`：已脫敏的 `world.yml` 範例
- `docs/gm_commands.md`：基於 `CommandPackets` 核對的 47 條真實 GM 指令手冊
- `docs/items_zh.md`：物品 VNum 繁體中文對照表
- `gm-tool/`：零外部依賴、純唯讀的 Python 3 Web GM 查表與指令生成工具

---

## 一、服務端漢化（CP950 編解碼 + 資料庫 I18N）

### 1. 套用源碼補丁
```bash
git clone https://github.com/NosCoreIO/NosCore.git
cd NosCore
git checkout 76d450b
git apply /path/to/noscore-zh-patch/patches/noscore-zh-mod.patch
```
補丁會在服務端新增 `Cp950WorldDecoder` / `Cp950WorldEncoder`，讓 WorldServer 正確處理繁體中文 `CP950` 封包（聊天、角色名、自訂商店等），並包含若干單機便利改動與擴充 GM 指令。

### 2. 匯入繁體中文 I18N SQL
先備份自己的資料庫後，將 `sql/i18n_zh_live.sql` 匯入 `noscore` 資料庫：
```bash
psql -h 127.0.0.1 -p 5432 -U postgres -d noscore -f /path/to/noscore-zh-patch/sql/i18n_zh_live.sql
```
此腳本以 `INSERT ... ON CONFLICT DO UPDATE` 方式更新 `I18NNpcMonsterTalk` 與 `I18NQuest` 的 `RegionType = 0` 繁體詞條，可重複執行。

---

## 二、客戶端漢化（需自備原版歐服/港服資源）

> **注意**：本倉庫**不包含**任何 `.NOS` 或 `.exe` 檔案，請自行準備合法的原版歐服（UK）與港服（HK）客戶端資源。

### 1. 準備原版解包目錄
使用社群 `.NOS` 解包/封包工具（如 NosPackTool），將資源解包為以下結構：
```text
./work/
├── eu-unpacked/
│   ├── NScliData_UK/      # 內含 conststring.dat、manifest.json
│   └── NSlangData_UK/     # 內含 _code_uk_*.txt、manifest.json
└── hk-unpacked/
    ├── NScliData/         # 內含 conststring.dat
    └── NSlangData/        # 內含 _code_hk_*.txt
```

### 2. 合併港服繁體文本
```bash
python3 tools/merge_hk_cp950.py \
  --eu-dir ./work/eu-unpacked \
  --hk-dir ./work/hk-unpacked \
  --merged-dir ./work/merged-hk-cp950 \
  --out-dir ./work/out-hk-cp950
```
- 按 key 將港服 `CP950` 位元組替換進歐服 `conststring.dat` 與 `_code_uk_*.txt`。
- 自動校驗 `printf` 格式符（`%d` / `%s` 等），不匹配時自動保留英文以防客戶端閃退。
- 清洗回退英文條目中的 `CP1252` 彎引號/破折號，並同步刷新 `manifest.json` 檔案大小。
- 合併統計與異常細節輸出至 `./work/out-hk-cp950/merge_report.txt`。

### 3. 生成增強版 CP950 `conststring.dat`
```bash
python3 tools/build_conststring_v2.py \
  --eu-dir ./work/eu-unpacked/NScliData_UK \
  --hk-dir ./work/hk-unpacked/NScliData \
  --staging-dir ./work/merged-hk-cp950-v2/NScliData_UK \
  --out-dir ./work/out-hk-cp950-v2
```
- 透過 `<NEW_TYPE><...>` 索引自動恢復占位符順序對調但語意一致的港服詞條。
- 額外套用 36 條精選高頻 UI 繁中覆寫（嚴格 `cp950` 編碼與格式符一致校驗）。
- 報告輸出至 `./work/out-hk-cp950-v2/v2_report.txt`。

### 4. 重新封包並替換 `.NOS`
使用你的 `.NOS` 封包工具將以下兩個合併目錄重新封包：
- `./work/merged-hk-cp950/NSlangData_UK` → `NSlangData_UK.NOS`
- `./work/merged-hk-cp950-v2/NScliData_UK` → `NScliData_UK.NOS`

備份原檔後替換至客戶端資源目錄（建議同時確認客戶端連線設定指向你的測試服位址）。

### 5. 修補客戶端可執行檔與編碼/字型要求
```bash
python3 tools/patch_client_zh.py \
  --src ./NostaleClientX.exe \
  --dst ./NostaleClientX_zh.exe
```
腳本會執行嚴格位元組斷言後套用以下補丁，並自動重算 PE CheckSum：
1. 在 `.rdata` 寫入 Delphi AnsiString `mingliu.ttc` 與 `MingLiU`，並將 4 處字型指標由 `tahoma` 重指向 `MingLiU`。
2. 將 UK 啟動語系分支由 `0x0809`（`en-GB`）改為 `0x0C04`（`zh-HK` / `CP950`）。
3. 將 Delphi `DefaultUserCodePage` 由 `CP_THREAD_ACP (3)` 改為 `950`。
4. 重新計算並寫入 `PE OptionalHeader.CheckSum`。

> **執行環境要求（非常重要）**：
> - **字型**：Windows 系統需安裝繁體中文補充字型（含 `mingliu.ttc` / `MingLiU` 細明體）。
> - **代碼頁**：客戶端以 `CP950` 渲染文字與輸入聊天。若在簡體中文或英文版 Windows 上執行，建議使用 **Locale Emulator**（選擇「香港/台灣繁體中文」）啟動 `NostaleClientX_zh.exe`，或將系統「非 Unicode 程式的語言」設為繁體中文（台灣/香港），否則聊天輸入或部分 UI 仍可能出現亂碼。
> - **版本相容**：`patch_client_zh.py` 內的偏移與斷言針對對應版本的 `NostaleClientX.exe`；若原版位元組不符會主動報錯中止，不會強行寫入損壞檔案。

---

## 三、可選單機體驗優化與維運工具

### 1. 自訂測試商店 SQL（選用）
確認備份後按順序執行：
```bash
psql -h 127.0.0.1 -p 5432 -U postgres -d noscore -f sql/insert_custom_shops_8.sql
psql -h 127.0.0.1 -p 5432 -U postgres -d noscore -f sql/update_item_prices_shops_201_208.sql
```
會在遊戲內加入 8 間測試商店（ShopId `201`–`208`）並調整相關物品價格。

### 2. 服務端倍率與 Act4 船期範例
將 `config/world.yml.example` 複製為 NosCore 的 `configuration/world.yml`（預設保留 `XpRate: 5`、`JobXpRate: 5`、`HeroXpRate: 5`、`DropRate: 3`、`FairyXpRate: 5`、`GoldRate: 1` 與 `Act4Ship` 週期調整），並透過環境變數填入實際設定：
- `MASTER_PASSWORD`
- `DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD`
- `HOST`（並視需要修改 `DisplayHost`）

### 3. 純唯讀 Web GM 查表與指令工具（`gm-tool/`）
零外部 Python 依賴（僅使用 Python 3 標準庫 + 唯讀 `psql`），支援物品 / 地圖 / 怪物繁英雙語搜尋、一鍵複製 `$CreateItem` / `$Teleport` / `$SpawnMonster` / `$Mate`、47 條真實 GM 指令速查，以及瀏覽器 `localStorage` 收藏與最近複製記錄：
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

### 4. 速查文檔
- `docs/gm_commands.md`：47 條真實已註冊 GM 指令完整語法與範例
- `docs/items_zh.md`：物品 `VNum` 繁體中文對照表

---

本倉庫內容僅供個人本地測試與學習交流使用。
