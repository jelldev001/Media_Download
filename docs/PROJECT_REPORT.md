# ບົດລາຍງານໂຄງງານ

## Velo — Media Downloader

**ສະຖານສຶກສາ:** [ຕື່ມຊື່ມະຫາວິທະຍາໄລ/ວິທະຍາໄລ]  
**ຄະນະ/ພາກວິຊາ:** [ຕື່ມ]  
**ລາຍວິຊາ:** [ຕື່ມ]  
**ຜູ້ຈັດທຳ:** [ຕື່ມຊື່ ແລະ ລະຫັດນັກສຶກສາ]  
**ອາຈານທີ່ປຶກສາ:** [ຕື່ມ]  
**ວັນທີ:** [ຕື່ມ]  
**ສົກຮຽນ:** [ຕື່ມ]

> ໝາຍເຫດ: ຊ່ອງທີ່ຢູ່ໃນ [ ] ແມ່ນຂໍ້ມູນທີ່ຜູ້ຈັດທຳຕ້ອງເພີ່ມເອງ. ເນື້ອຫາດ້ານລຸ່ມອ້າງອີງຈາກ source code ທີ່ຢູ່ໃນ repository ປັດຈຸບັນ.

---

## ບົດຄັດຫຍໍ້

Velo — Media Downloader ແມ່ນໂປຣແກຣມ Desktop ທີ່ພັດທະນາດ້ວຍ Python ແລະ PyQt6. ໂປຣແກຣມມີຈຸດປະສົງເພື່ອຊ່ວຍຜູ້ໃຊ້ຄົ້ນຫາສື່, ປ້ອນ URL, ເລືອກຮູບແບບ MP4 ຫຼື MP3, ເລືອກຄຸນນະພາບວິດີໂອ, ດາວໂຫຼດ ແລະ ຈັດການໄຟລ໌ສື່ທີ່ເກັບໄວ້ໃນເຄື່ອງ. ລະບົບໃຊ້ yt-dlp ສຳລັບຄົ້ນຫາ/ດຶງຂໍ້ມູນ/ດາວໂຫຼດ, SQLite ສຳລັບບັນທຶກປະຫວັດ ແລະ Playlist, ແລະ Qt Multimedia ສຳລັບຫຼິ້ນໄຟລ໌ທ້ອງຖິ່ນ.

ຟັງຊັນຫຼັກປະກອບມີ Downloads, My Library, History, Discover, Playlists ແລະ Player. ໂຄງສ້າງໂປຣແກຣມແຍກສ່ວນ UI, downloader, database, search dialog ແລະ player ອອກຈາກກັນ ເພື່ອໃຫ້ອ່ານແລະບຳລຸງຮັກສາງ່າຍ.

---

## 1. ຄວາມເປັນມາ ແລະ ເນື້ອຫາຂອງໂຈດ

ປັດຈຸບັນຜູ້ໃຊ້ສາມາດຮັບຊົມສື່ຜ່ານ Internet ໄດ້ຫຼາຍຮູບແບບ. ແຕ່ເມື່ອຕ້ອງການເກັບສື່ໄວ້ໃນອຸປະກອນເພື່ອໃຊ້ງານພາຍຫຼັງ, ຜູ້ໃຊ້ອາດຕ້ອງຈັດການຫຼາຍຂັ້ນຕອນ ເຊັ່ນ ຄົ້ນຫາສື່, ຄັດລອກ URL, ເລືອກຮູບແບບໄຟລ໌, ກວດເບິ່ງຄວາມຄືບໜ້າ ແລະ ຈັດເກັບໄຟລ໌.

ໂຄງງານ Velo ຈຶ່ງຖືກອອກແບບເປັນ Desktop Application ເພື່ອລວມຂັ້ນຕອນເຫຼົ່ານີ້ໄວ້ໃນໜ້າຈໍດຽວ. ຜູ້ໃຊ້ສາມາດຄົ້ນຫາສື່ຈາກ YouTube ຫຼື ປ້ອນ URL ເອງ, ເລືອກຮູບແບບໄຟລ໌, ຕິດຕາມການດາວໂຫຼດ ແລະ ຈັດການສື່ທີ່ບັນທຶກໄວ້ໃນເຄື່ອງ.

### 1.1 ບັນຫາທີ່ໂຄງງານຕ້ອງການແກ້ໄຂ

1. ການຄົ້ນຫາ ແລະ ການເພີ່ມ URL ເພື່ອດາວໂຫຼດຄວນຢູ່ໃນຈຸດດຽວ.
2. ຜູ້ໃຊ້ຄວນເລືອກຮູບແບບ MP4/MP3 ແລະ ຄຸນນະພາບທີ່ຕ້ອງການໄດ້.
3. ຜູ້ໃຊ້ຄວນເຫັນສະຖານະ ແລະ ເປີເຊັນຄວາມຄືບໜ້າໃນຂະນະດາວໂຫຼດ.
4. ປະຫວັດການດາວໂຫຼດ ແລະ Playlist ຄວນຖືກບັນທຶກເພື່ອນຳກັບມາໃຊ້ໄດ້.
5. ສື່ທີ່ດາວໂຫຼດແລ້ວຄວນສາມາດຫຼິ້ນຈາກໄຟລ໌ທ້ອງຖິ່ນໄດ້.

---

## 2. ຈຸດປະສົງຂອງໂຄງງານ

1. ເພື່ອພັດທະນາ Desktop Application ສຳລັບດາວໂຫຼດສື່.
2. ເພື່ອໃຫ້ຜູ້ໃຊ້ຄົ້ນຫາສື່ ຫຼື ປ້ອນ URL ເອງໄດ້.
3. ເພື່ອຮອງຮັບການເລືອກຮູບແບບ MP4 ແລະ MP3 ພ້ອມກຳນົດຄຸນນະພາບວິດີໂອ.
4. ເພື່ອບັນທຶກປະຫວັດ ແລະ ຈັດກຸ່ມສື່ໃນ Playlist.
5. ເພື່ອສາມາດຫຼິ້ນສື່ຈາກເຄື່ອງ, ຄວບຄຸມ Play/Pause, Previous/Next, ເລື່ອນຕຳແໜ່ງການຫຼິ້ນ ແລະ ປັບສຽງໄດ້.
6. ເພື່ອຝຶກການອອກແບບ UI, ການແຍກ Module, ການໃຊ້ Thread ແລະ ການເຊື່ອມຕໍ່ Database.

---

## 3. ຂອບເຂດຂອງລະບົບ

### 3.1 ຟັງຊັນທີ່ມີຢູ່ໃນ source code

| ຟັງຊັນ | ລາຍລະອຽດ |
|---|---|
| Downloads | ປ້ອນ URL ໜຶ່ງລິ້ງ ຫຼື ຫຼາຍລິ້ງ; ເລືອກ MP4/MP3 ແລະ ຄຸນນະພາບ; ເບິ່ງ progress ແລະ ຍົກເລີກ download |
| Analyze links | ດຶງຂໍ້ມູນຂອງ URL ເຊັ່ນ title, creator, duration ແລະ ຈຳນວນ format ທີ່ມີ |
| Discover | ຄົ້ນຫາສື່ໃນ YouTube ແລະ ເລືອກຜົນຄົ້ນຫາເພື່ອເພີ່ມໃສ່ Downloads |
| My Library | ສະແດງສື່ທີ່ມີສະຖານະ completed ແລະ ໄຟລ໌ຍັງຢູ່ໃນເຄື່ອງ |
| History | ສະແດງປະຫວັດ, ຮູບແບບ, ຄຸນນະພາບ, ວັນທີ; ສາມາດລຶບ record ແລະ ເປີດ folder ໄດ້ |
| Playlists | ສ້າງ, ລຶບ Playlist ແລະ ເພີ່ມລາຍການຈາກ History |
| Player | ຫຼິ້ນໄຟລ໌ local, Play/Pause, Previous/Next, seek ແລະ ປັບ volume |
| Storage | ກຳນົດ folder ສຳລັບບັນທຶກໄຟລ໌ ແລະ ສະແດງການໃຊ້ພື້ນທີ່ disk |

### 3.2 ຮູບແບບ ແລະ ຄຸນນະພາບ

- MP4: Best, 1080p, 720p, 480p ແລະ 360p.
- MP3: ດຶງ audio ແລະ ປ່ຽນເປັນ MP3 ໂດຍກຳນົດ preferred quality 192 kbps ໃນ downloader.
- ການຄົ້ນຫາໃນ Discover ໃຊ້ YouTube search ແລະ ຈຳກັດຜົນຄົ້ນຫາສູງສຸດ 20 ລາຍການຕໍ່ຄຳຄົ້ນຫາ.
- Analyze links ໃນໂຄດປັດຈຸບັນວິເຄາະ URL ລາຍການທຳອິດທີ່ຜູ້ໃຊ້ປ້ອນ.

### 3.3 ສິ່ງທີ່ບໍ່ຢູ່ໃນຂອບເຂດປັດຈຸບັນ

- ບໍ່ມີລະບົບສະມາຊິກ, login ຫຼື cloud account.
- ບໍ່ມີ cloud synchronization; ຂໍ້ມູນແລະ media ຢູ່ໃນເຄື່ອງຜູ້ໃຊ້.
- ການຄົ້ນຫາໃນ Discover ຖືກລະບຸໃຫ້ໃຊ້ YouTube search; ບໍ່ຄວນອ້າງວ່າມີ search ທຸກເວັບ.
- ຄວາມສາມາດດາວໂຫຼດຂຶ້ນກັບແຫຼ່ງສື່, Internet, ຮູບແບບທີ່ມີ ແລະ ຂໍ້ຈຳກັດຂອງເວັບຕົ້ນທາງ.

---

## 4. ເຄື່ອງມື ແລະ ເຕັກໂນໂລຊີ

| ເຕັກໂນໂລຊີ | ໜ້າທີ່ໃນໂຄງງານ |
|---|---|
| Python 3.13 | ພາສາຫຼັກໃນການຂຽນໂປຣແກຣມ |
| PyQt6 | ສ້າງ Desktop UI ແລະ ຈັດການ event |
| yt-dlp | ຄົ້ນຫາ, ດຶງ metadata ແລະ ດາວໂຫຼດ media |
| SQLite | ບັນທຶກ download history ແລະ playlists |
| Qt Multimedia | ຫຼິ້ນ local media ຜ່ານ QMediaPlayer ແລະ QAudioOutput |
| QThread / pyqtSignal | ແຍກວຽກຄົ້ນຫາ, ວິເຄາະ ແລະ ດາວໂຫຼດອອກຈາກ UI thread |
| QSettings | ຈື່ຈຳ output folder ແລະ playback state ບາງສ່ວນ |
| FFmpeg | ເຄື່ອງມືພາຍນອກທີ່ yt-dlp ໃຊ້ສຳລັບລວມ stream ຫຼື ແປງ audio |

### 4.1 ຄວາມຕ້ອງການເບື້ອງຕົ້ນ

ອີງຕາມ pyproject.toml ແລະ uv.lock ຂອງ repository:

- Python 3.13.17 (ລັອກໄວ້ໃນ .python-version)
- uv 0.13.16
- PyQt6, yt-dlp ແລະ requests
- Deno 2.9.9
- imageio-ffmpeg ສຳລັບ FFmpeg executable

uv.lock ເກັບລັອກເວີຊັນ packages ທັງໝົດລວມທັງ dependencies ທີ່ຕິດຕັ້ງຕໍ່ເນື່ອງ.

### 4.2 ວິທີຕິດຕັ້ງ ແລະ ເປີດໂປຣແກຣມ

ຕິດຕັ້ງ uv ແລ້ວໃຊ້ຄຳສັ່ງຊຸດດຽວກັນໃນ macOS, Windows ແລະ Linux:

~~~bash
uv python install
uv sync --locked --all-groups
uv run --locked python scripts/verify_environment.py
uv run --locked python main.py
~~~

uv ອ່ານເວີຊັນ Python ຈາກ .python-version, ສ້າງ .venv ແລະຕິດຕັ້ງ packages ຈາກ uv.lock. ບໍ່ຈຳເປັນຕ້ອງ activate virtual environment ຫຼືປ່ຽນ Python ລະບົບທີ່ມີຢູ່.

---

## 5. ໂຄງສ້າງໂປຣແກຣມ

Repository ແບ່ງສ່ວນການເຮັດວຽກອອກເປັນໄຟລ໌ຫຼັກດັ່ງນີ້:

| ໄຟລ໌ | ໜ້າທີ່ |
|---|---|
| main.py | ສ້າງ MainWindow, UI ຫຼັກ, ຈັດການ downloads, history, library, discover ແລະ playlists |
| downloader.py | ມີ InfoFetcher, Downloader, SearchWorker ແລະ parse_multi_urls |
| database.py | ສ້າງ SQLite tables ແລະ ຈັດການ CRUD ຂອງ downloads/playlists |
| player.py | ສ້າງ PlayerWidget ແລະ ຄວບຄຸມການຫຼິ້ນ local media |
| search_dialog.py | ສ້າງໜ້າຕ່າງຄົ້ນຫາ, ສະແດງຜົນ ແລະ ເລືອກລາຍການ |
| pyproject.toml / uv.lock | ລະບຸ dependencies ແລະລັອກເວີຊັນ packages ສຳລັບທຸກ OS |
| README.md | ອະທິບາຍໂຄງງານ ແລະ ຂັ້ນຕອນຕິດຕັ້ງ |

### 5.1 ພາບລວມສະຖາປັດຕະຍະກຳ

~~~mermaid
flowchart LR
    U[User] --> UI[MainWindow - PyQt6]
    UI --> SD[SearchDialog]
    SD --> SW[SearchWorker - QThread]
    UI --> IF[InfoFetcher - QThread]
    UI --> DW[Downloader - QThread]
    SW --> YT[yt-dlp / YouTube Search]
    IF --> YT
    DW --> YT
    DW --> FS[Local Media Files]
    UI --> DB[Database Class]
    DB --> SQL[(SQLite history.db)]
    UI --> PW[PlayerWidget]
    PW --> QM[QMediaPlayer / QAudioOutput]
    PW --> QS[QSettings]
~~~

ຄຳອະທິບາຍ:

1. MainWindow ເປັນສູນກາງຂອງ UI ແລະ ຮັບ event ຈາກຜູ້ໃຊ້.
2. SearchDialog ແລະ SearchWorker ຈັດການການຄົ້ນຫາ ໂດຍບໍ່ໃຫ້ວຽກຄົ້ນຫາໄປຂັດຂວາງ UI.
3. InfoFetcher ດຶງ metadata ຂອງ URL ໂດຍບໍ່ດາວໂຫຼດໄຟລ໌.
4. Downloader ເຮັດວຽກດາວໂຫຼດ ແລະ ສົ່ງ progress/result ກັບມາຫາ MainWindow.
5. Database ບັນທຶກ download history ແລະ Playlist ໃນ SQLite.
6. PlayerWidget ຫຼິ້ນໄຟລ໌ທ້ອງຖິ່ນ ແລະ ໃຊ້ QSettings ບັນທຶກສະຖານະການຫຼິ້ນບາງສ່ວນ.

---

## 6. ຂັ້ນຕອນການເຮັດວຽກ

### 6.1 ຂັ້ນຕອນຄົ້ນຫາ ແລະ ເລືອກສື່

1. ຜູ້ໃຊ້ເຂົ້າໜ້າ Discover ຫຼື Search.
2. ປ້ອນຄຳຄົ້ນຫາ.
3. SearchWorker ສ້າງ YouTube search query ແລະ ດຶງຜົນສູງສຸດ 20 ລາຍການ.
4. SearchDialog ສະແດງຊື່ສື່, creator, duration ແລະ URL.
5. ຜູ້ໃຊ້ເລືອກລາຍການ ແລະ ກຳນົດ format/quality.
6. URL ທີ່ເລືອກຈະຖືກສົ່ງໄປຫາໜ້າ Downloads.

### 6.2 ຂັ້ນຕອນດາວໂຫຼດ

~~~mermaid
flowchart TD
    A([Start]) --> B{ປ້ອນ URL ຫຼື Search?}
    B -->|Search| C[ຄົ້ນຫາ YouTube]
    C --> D[ເລືອກລາຍການ]
    B -->|Paste URL| E[ອ່ານ URL ໂດຍກົງ]
    D --> F[ເລືອກ MP4/MP3 ແລະ Quality]
    E --> F
    F --> G{URL ມີຂໍ້ມູນບໍ?}
    G -->|ບໍ່ມີ| H[ແຈ້ງໃຫ້ປ້ອນ URL]
    H --> Z([End])
    G -->|ມີ| I[ສ້າງ Downloader Thread]
    I --> J[yt-dlp ດາວໂຫຼດ]
    J --> K[ສົ່ງ Progress ໃຫ້ UI]
    K --> L{ດາວໂຫຼດສຳເລັດ?}
    L -->|ບໍ່ສຳເລັດ| M[ສະແດງ Failed]
    L -->|ສຳເລັດ| N[ເກັບໄຟລ໌ໃນ Output Folder]
    N --> O[ບັນທຶກ History ໃນ SQLite]
    O --> P[ສະແດງໃນ Library/History]
    M --> Z
    P --> Z
~~~

### 6.3 ຂັ້ນຕອນການຫຼິ້ນສື່

1. ຜູ້ໃຊ້ເລືອກໄຟລ໌ຈາກ Library, History ຫຼື Playlist.
2. PlayerWidget ກວດວ່າ path ຂອງໄຟລ໌ຍັງມີຢູ່.
3. QMediaPlayer ໂຫຼດໄຟລ໌ຜ່ານ local file URL.
4. ຜູ້ໃຊ້ຄວບຄຸມ Play/Pause, Previous/Next, seek ແລະ volume.
5. ໂປຣແກຣມບັນທຶກ current file, queue, index ແລະ position ຜ່ານ QSettings.
6. ເມື່ອເປີດໂປຣແກຣມອີກຄັ້ງ ລະບົບຈະພະຍາຍາມກູ້ queue, position ແລະ playback state: ຖ້າກ່ອນປິດກຳລັງຫຼິ້ນຈະຫຼິ້ນຕໍ່ຈາກຈຸດເກົ່າ, ແຕ່ຖ້າກ່ອນປິດເປັນ paused ຈະກູ້ມາໃນສະຖານະ paused.

---

## 7. ການອອກແບບ Database

ໂຄງງານໃຊ້ SQLite ໂດຍໄຟລ໌ຖານຂໍ້ມູນມີຊື່ເລີ່ມຕົ້ນວ່າ history.db. ໃນ database.py ມີ 3 tables:

### 7.1 Table: downloads

| Field | ຄວາມໝາຍ |
|---|---|
| id | Primary key ແບບ auto increment |
| url | URL ຕົ້ນທາງ |
| title | ຊື່ສື່ |
| format_type | ຮູບແບບ MP4/MP3 |
| quality | ຄຸນນະພາບທີ່ເລືອກ |
| file_path | ທີ່ຢູ່ໄຟລ໌ໃນເຄື່ອງ |
| thumbnail | ຊ່ອງເກັບ thumbnail |
| duration | ໄລຍະເວລາຂອງສື່ |
| status | ສະຖານະຂອງ download |
| created_at | ວັນເວລາທີ່ສ້າງ record |

### 7.2 Table: playlists

| Field | ຄວາມໝາຍ |
|---|---|
| id | Primary key |
| name | ຊື່ Playlist; ກຳນົດ UNIQUE |
| created_at | ວັນເວລາທີ່ສ້າງ |

### 7.3 Table: playlist_items

| Field | ຄວາມໝາຍ |
|---|---|
| id | Primary key |
| playlist_id | ID ຂອງ Playlist |
| download_id | ID ຂອງ download record |
| position | ລຳດັບລາຍການໃນ Playlist |

### 7.4 ຄວາມສຳພັນຂອງຕາຕະລາງ

~~~mermaid
erDiagram
    DOWNLOADS ||--o{ PLAYLIST_ITEMS : included_in
    PLAYLISTS ||--o{ PLAYLIST_ITEMS : contains
    DOWNLOADS {
        INTEGER id PK
        TEXT url
        TEXT title
        TEXT format_type
        TEXT quality
        TEXT file_path
        TEXT thumbnail
        INTEGER duration
        TEXT status
        TEXT created_at
    }
    PLAYLISTS {
        INTEGER id PK
        TEXT name UK
        TEXT created_at
    }
    PLAYLIST_ITEMS {
        INTEGER id PK
        INTEGER playlist_id FK
        INTEGER download_id FK
        INTEGER position
    }
~~~

ໝາຍເຫດ: ຕາຕະລາງ downloads ມີ field thumbnail ແລະ duration ແຕ່ flow ບັນທຶກ download ໃນ main.py ປັດຈຸບັນສົ່ງຄ່າຫວ່າງ ແລະ 0 ຕາມລຳດັບ. ດັ່ງນັ້ນບໍ່ຄວນອ້າງວ່າລະບົບບັນທຶກ thumbnail/duration ຈາກ download ໄດ້ຄົບແລ້ວ.

---

## 8. ໂຄດໂປຣແກຣມສຳຄັນ

### 8.1 ການແຍກ URL ຫຼາຍລາຍການ

ຟັງຊັນ parse_multi_urls ໃນ downloader.py ແຍກ URL ທີ່ຜູ້ໃຊ້ປ້ອນ ໂດຍໃຊ້ comma ຫຼື newline ເປັນຕົວຄັ່ນ.

~~~python
def parse_multi_urls(text):
    parts = re.split(r'[\n,]+', text)
    urls = []
    for part in parts:
        part = part.strip()
        if part:
            urls.append(part)
    return urls
~~~

### 8.2 ການເລືອກ format

Downloader ໃຊ້ format selector ເພື່ອເລືອກ stream ທີ່ຕົງກັບຮູບແບບທີ່ຜູ້ໃຊ້ຕ້ອງການ.

~~~python
def _build_format(self, info):
    if self.fmt == "mp3":
        return "bestaudio/best"

    if self.quality == "best":
        return "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"

    return (
        f"bestvideo[height<={self.quality}][ext=mp4]+"
        "bestaudio[ext=m4a]/best[height<="
        f"{self.quality}][ext=mp4]/best"
    )
~~~

ສຳລັບ MP3 ລະບົບໃຊ້ FFmpegExtractAudio postprocessor ແລະ ກຳນົດ preferredquality ເປັນ 192.

### 8.3 ການຕິດຕາມ Progress

Downloader ຮັບ progress hook ຈາກ yt-dlp, ຄິດໄລ່ເປີເຊັນຈາກ bytes ທີ່ດາວໂຫຼດແລ້ວ ແລະ ສົ່ງ signal ກັບໄປ UI.

~~~python
total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
downloaded = d.get("downloaded_bytes", 0)
percent = (downloaded / total * 100) if total else 0
self.progress.emit(self.url, int(percent), speed)
~~~

### 8.4 ການບັນທຶກ Download History

Database class ໃຊ້ SQL INSERT ເພື່ອບັນທຶກລາຍການ download ລົງ downloads table. ການໃຊ້ parameterized query ຊ່ວຍຫຼີກລ້ຽງການນຳຄ່າ input ໄປຕໍ່ຂໍ້ຄວາມ SQL ໂດຍກົງ.

~~~python
c.execute(
    """INSERT INTO downloads
       (url, title, format_type, quality, file_path,
        thumbnail, duration, status, created_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
    (url, title, fmt, quality, file_path, thumbnail,
     duration, status, datetime.now().isoformat())
)
~~~

### 8.5 ການຈື່ຈຳສະຖານະ Player

PlayerWidget ບັນທຶກ current file, title, position, current index ແລະ queue ຜ່ານ QSettings. ຄ່າ was_playing ກໍຖືກຂຽນລົງ settings ເຊັ່ນກັນ.

~~~python
self.settings.setValue("player/current_file", self.current_file)
self.settings.setValue("player/current_title", self.current_title)
self.settings.setValue("player/position_ms", int(self.player.position()))
self.settings.setValue("player/current_index", self.current_index)
self.settings.setValue(
    "player/queue", json.dumps(self.queue, ensure_ascii=False)
)
~~~

ຫຼັງປັບປຸງ Player ຈະອ່ານຄ່າ was_playing ທີ່ບັນທຶກໄວ້: ຖ້າກ່ອນປິດ app ກຳລັງຫຼິ້ນ ຈະກູ້ໄຟລ໌ແລະຕຳແໜ່ງພ້ອມຫຼິ້ນຕໍ່; ຖ້າກ່ອນປິດເປັນ paused ຈະກູ້ແລະຢຸດໄວ້.

---

## 9. ການທົດສອບທີ່ຄວນເຮັດ

ຕາຕະລາງນີ້ແມ່ນ test checklist ສຳລັບທົດສອບໃນເຄື່ອງຈິງ. ບໍ່ແມ່ນຜົນທົດສອບທີ່ຢືນຢັນແລ້ວ.

| ລຳດັບ | ກໍລະນີທົດສອບ | ຜົນທີ່ຄາດຫວັງ | ຜົນຈິງ |
|---|---|---|---|
| 1 | ເປີດ app | ໜ້າຫຼັກສະແດງຄົບ | [ຕື່ມ] |
| 2 | ຄົ້ນຫາໃນ Discover | ສະແດງຜົນຄົ້ນຫາ ແລະ URL | [ຕື່ມ] |
| 3 | ປ້ອນ URL ຫຼາຍລິ້ງ | ແຍກ URL ຕາມ newline/comma | [ຕື່ມ] |
| 4 | ດາວໂຫຼດ MP4 | ບັນທຶກ video ແລະ ສະແດງ progress | [ຕື່ມ] |
| 5 | ດາວໂຫຼດ MP3 | ໄດ້ໄຟລ໌ MP3 ເມື່ອ FFmpeg ພ້ອມ | [ຕື່ມ] |
| 6 | ຍົກເລີກ download | ສະຖານະປ່ຽນເປັນ Cancelled | [ຕື່ມ] |
| 7 | ເປີດ History ຫຼັງ download | ສະແດງລາຍການທີ່ບັນທຶກ | [ຕື່ມ] |
| 8 | ຫຼິ້ນຈາກ Library | ເປີດ local media ໄດ້ | [ຕື່ມ] |
| 9 | ສ້າງ Playlist ແລະ ເພີ່ມລາຍການ | ສະແດງ Playlist items | [ຕື່ມ] |
| 10 | ປິດ app ໃນຂະນະ Player ກຳລັງຫຼິ້ນ ແລ້ວເປີດໃໝ່ | ກູ້ໄຟລ໌ ແລະ ຕຳແໜ່ງ ແລະ ຫຼິ້ນຕໍ່ | [ຕື່ມ] |
| 11 | ປິດ app ໃນຂະນະ Player ເປັນ paused ແລ້ວເປີດໃໝ່ | ກູ້ຕຳແໜ່ງເກົ່າ ແລະ ຍັງ paused | [ຕື່ມ] |
| 12 | ກົດ Play ຈາກ download row ຫຼັງ download ສຳເລັດ | ເປີດ local media ໄດ້ ແລະ ໃຊ້ player queue ໄດ້ | [ຕື່ມ] |

---

## 10. ຂໍ້ຈຳກັດ ແລະ ຈຸດທີ່ຄວນກວດກ່ອນສາທິດ

ໃນ PR ນີ້ໄດ້ແກ້ສອງຈຸດຈາກ code review: (1) callback ປຸ່ມ Play ຈະໃຊ້ record ທີ່ຫາກບັນທຶກລົງ SQLite ແລ້ວ ແທນຕົວແປທີ່ບໍ່ມີໃນ scope, ແລະ (2) Player ອ່ານ was_playing ເພື່ອກູ້ສະຖານະການຫຼິ້ນ. ຍັງມີຈຸດທີ່ຄວນກວດ/ປັບປຸງດັ່ງນີ້:

1. **FFmpeg:** ບໍ່ຢູ່ໃນ requirements.txt ແຕ່ downloader ເອີ້ນໃຊ້ FFmpeg postprocessor ສຳລັບ MP3 ແລະ ການລວມ stream. ຕ້ອງຕິດຕັ້ງ FFmpeg ແຍກໃນ operating system ແລະ ກວດວ່າເອີ້ນໃຊ້ໄດ້.
2. **Analyze links:** ເມື່ອປ້ອນຫຼາຍ URL ຟັງຊັນນີ້ວິເຄາະພຽງ URL ທຳອິດ.
3. **ຂໍ້ມູນ thumbnail/duration:** database ມີ field ຮອງຮັບ ແຕ່ download flow ປັດຈຸບັນບັນທຶກ thumbnail ເປັນຄ່າຫວ່າງ ແລະ duration ເປັນ 0.
4. **ສະພາບ Internet ແລະຂໍ້ຈຳກັດຕົ້ນທາງ:** ການຄົ້ນຫາ/ດາວໂຫຼດຈຳເປັນຕ້ອງມີ Internet ແລະ ຂຶ້ນກັບວ່າຕົ້ນທາງອະນຸຍາດໃຫ້ດຶງສື່ໄດ້ຫຼືບໍ່.

**ຄຳແນະນຳ:** ກ່ອນນຳສະເໜີ ໃຫ້ທົດສອບ download MP4/MP3, ປຸ່ມ Play ຫຼັງ download ສຳເລັດ, ການກູ້ playback state ທັງກໍລະນີ playing/paused ແລະ ການບັນທຶກ History ຈາກເຄື່ອງຈິງ. ຢ່າອ້າງວ່າ test case ໃດຜ່ານ ຖ້າຍັງບໍ່ໄດ້ທົດສອບ.

---

## 11. ສະຫຼຸບ

ໂຄງງານ Velo — Media Downloader ເປັນ Desktop Application ທີ່ລວມການຄົ້ນຫາ, ການປ້ອນ URL, ການເລືອກ format/quality, ການດາວໂຫຼດ, ການບັນທຶກ history, ການຈັດກຸ່ມ Playlist ແລະ ການຫຼິ້ນ local media ໄວ້ໃນໂປຣແກຣມດຽວ.

ການພັດທະນານີ້ໄດ້ນຳໃຊ້ຄວາມຮູ້ Python, GUI programming, Threading, SQLite ແລະ Multimedia playback. ໂຄງສ້າງທີ່ແຍກໄຟລ໌ຕາມໜ້າທີ່ຊ່ວຍໃຫ້ສາມາດພັດທະນາຕໍ່ໄດ້. ໃນຂັ້ນຕໍ່ໄປຄວນປັບປຸງ error handling, ການບັນທຶກ metadata ໃຫ້ຄົບ ແລະ ເພີ່ມ automated tests ເພື່ອຢືນຢັນການເຮັດວຽກ.

---

## 12. ເອກະສານອ້າງອີງ

1. Python Software Foundation. *Python 3 Documentation*. https://docs.python.org/3/
2. Riverbank Computing. *PyQt6 Documentation*. https://www.riverbankcomputing.com/static/Docs/PyQt6/
3. Qt Group. *Qt Multimedia — QMediaPlayer*. https://doc.qt.io/qt-6/qmediaplayer.html
4. yt-dlp contributors. *yt-dlp Documentation and README*. https://github.com/yt-dlp/yt-dlp
5. SQLite. *SQLite Documentation*. https://www.sqlite.org/docs.html
6. FFmpeg Project. *FFmpeg Documentation*. https://ffmpeg.org/documentation.html
7. Jell / jelldev001. *Media_Download source repository*. https://github.com/jelldev001/Media_Download

---

## ພາກຜະໜວກ: ແຫຼ່ງຂໍ້ມູນໃນ Repository

- main.py — MainWindow, UI pages, download actions, history/library, playlists ແລະ storage.
- downloader.py — InfoFetcher, Downloader, SearchWorker, URL parsing ແລະ progress hooks.
- database.py — SQLite schema ແລະ database operations.
- player.py — PlayerWidget, playback controls, queue ແລະ playback state.
- search_dialog.py — Search UI ແລະ ການເລືອກ search results.
- README.md / requirements.txt — ວິທີຕິດຕັ້ງ ແລະ dependencies.
