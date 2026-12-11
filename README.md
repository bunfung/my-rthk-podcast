# 講東講西私人 Podcast

由 Mac 讀取外置碟嘅 MP3 同 RSS，透過 Tailscale 提供畀自己嘅播放器。每日香港時間 08:00 由 macOS launchd 檢查平日同週日節目，沿用原有主持及嘉賓篩選。成功、冇新集或失敗都會用 Telegram bot 報告。日常運作唔需要開住 Codex、Muse 或 OpenClaw。

## 搬去另一部 Mac

1. 保留同備份原有音檔資料夾，連同 `feed.xml` 及 `last-scan.json` 一齊搬。接駁硬碟，登入目標 macOS 用戶，設定香港時區。Mac 在更新及供應音檔期間要保持清醒、在線及用戶已登入。鎖定畫面可以，登出會停用用戶 LaunchAgent。請確認新機登入鑰匙圈已解鎖。
2. 安裝 [Tailscale standalone](https://tailscale.com/download/mac)，登入同一個私人網絡。需要 Apple Command Line Tools 提供 Swift 同系統 Python。如未安裝，執行 `xcode-select --install` 並完成系統提示。
3. 下載或 clone 本 repo，喺 repo 根目錄執行 **`./install.command`**。可雙擊此檔。預設資料夾係 `/Volumes/My Passport/hkradiopodcast`；其他位置用 `./install.command --folder "/Volumes/磁碟名稱/資料夾"`。安裝程式會準備 Python 3.12、依賴、個人應用程式及登入後嘅 launchd 服務。首次安裝需要網絡。當 macOS 詢問時，允許 HKRadioPodcast 讀寫抽取式卷宗。
4. 新 Mac 首次需要原有 Telegram bot token 同 chat ID，按提示喺本機輸入。token 儲存在登入鑰匙圈，chat ID 儲存在權限 0600 嘅本機設定檔。唔好將 token 放入指令、GitHub 或聊天。舊 OpenClaw 安裝可以一次性用 `--import-openclaw` 讀取現有設定，平日唔會讀取 OpenClaw。初次由 IA 遷移可加 `--legacy-log /path/to/daily_update.log` 比對未列入舊 RSS 嘅本機音檔。
5. 安裝完成會顯示私人訂閱網址。喺 iPhone 連 Tailscale，用 5G 加入新網址，試播放、拖動及下載。用 `./podcast.command update` 觸發一次完整工作，確認原來 Telegram 對話收到結果。切換時只保留一部機嘅 08:00 排程。新機網址可能同原機不同。

只準備新機而未接管排程，可以先跑 `./install.command --stage`。確認本機測試成功後再執行一般安裝。工具唔會代你停另一部 Mac 上嘅工作。服務只在私人網絡提供，請勿開啟 Funnel。裝置離線時已下載嘅集數仍可收聽。

## 檢查及停用

- `./podcast.command status` 顯示 launchd、私人網址同最近執行紀錄。完整日誌喺 `~/Library/Application Support/HKRadioPodcast/service.log`。
- `./podcast.command update` 由 launchd 觸發更新。鎖可避免兩次更新同時處理同一個磁碟。更新失敗保留原 feed，每十分鐘重試。Telegram 發送失敗會保留通知，單獨再發。
- 退役舊 Mac 時，在舊機執行 `./retire.command`，停止此專案嘅服務及排程。硬碟資料、鑰匙圈、其他應用程式會保留。再跑安裝指令可以重新啟用。
- 如 Mac 特別設定了鑰匙圈自動鎖定，請在實際鎖屏狀態驗證 TG 能否發送。網絡中斷或電腦關機期間無法即時發出警報。

[Codex／Muse 使用嘅 SKILL.md](skills/rthk-podcast/SKILL.md)。repo 根目錄原有 IA 腳本及舊 RSS 為歷史相容檔案；正式流程唔會將私人網址、音檔、TG 憑證或新集數發佈到 GitHub。
