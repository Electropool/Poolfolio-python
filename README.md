# poolfolio — discord.py (Python)

A structured portfolio/profile system for Discord servers. Users submit their profiles via interactive slash commands, and the bot enforces strict channel formatting rules.

---

## 📁 Project Structure

```
poolfolio-python/
├── commands/
│   ├── __init__.py
│   ├── portfolio.py       # /portfolio command
│   └── setup.py           # /setup command
├── events/
│   ├── __init__.py
│   └── message_events.py  # Message deletion handler
├── database/
│   ├── __init__.py
│   └── db.py              # Async SQLite database layer
├── utils/
│   ├── __init__.py
│   ├── logger.py
│   ├── embeds.py
│   └── validation.py
├── bot.py                 # Entry point
├── requirements.txt
├── .env.example
├── poolfolio.service     # systemd service file
└── README.md
```

---

## 🤖 Creating a Discord Bot

1. Go to [https://discord.com/developers/applications](https://discord.com/developers/applications)
2. Click **New Application** → Name it `poolfolio`
3. Go to **Bot** tab → Click **Add Bot**
4. Under **Privileged Gateway Intents**, enable:
   - ✅ **SERVER MEMBERS INTENT**
   - ✅ **MESSAGE CONTENT INTENT**
5. Click **Reset Token** to generate your token — **copy it now**
6. Go to **OAuth2 → URL Generator**:
   - Scopes: `bot`, `applications.commands`
   - Bot Permissions: `Send Messages`, `Manage Messages`, `Embed Links`, `Read Message History`, `View Channels`
7. Copy the generated URL and open it in your browser to invite the bot

---

## 🔑 Required Bot Intents

| Intent | Required |
|---|---|
| GUILDS | ✅ |
| GUILD_MESSAGES | ✅ |
| MESSAGE_CONTENT | ✅ (Privileged) |
| GUILD_MEMBERS | ✅ (Privileged) |

---

## ⚙️ Environment Variables

Create a `.env` file in the project root (copy from `.env.example`):

```env
BOT_TOKEN=your_bot_token_here
CLIENT_ID=your_application_client_id
GUILD_ID=your_guild_id_for_dev   # Optional: omit for global commands
```

**Where to find these values:**
- `BOT_TOKEN` → Discord Developer Portal → Bot → Token
- `CLIENT_ID` → Discord Developer Portal → General Information → Application ID
- `GUILD_ID` → Right-click your server in Discord → Copy Server ID (Developer Mode must be on)

---

## 📦 Installing Dependencies

Requires **Python 3.10+** and **pip**.

```bash
# Clone or download the project
cd poolfolio-python

# (Recommended) Create a virtual environment
python3 -m venv venv
source venv/bin/activate       # Linux/macOS
# OR
venv\Scripts\activate          # Windows

# Install dependencies
pip install -r requirements.txt
```

---

## 🚀 Running the Bot

Commands register automatically on startup.

```bash
# Activate venv if not already
source venv/bin/activate

# Configure .env
cp .env.example .env
# Edit .env with your values

# Run the bot
python bot.py
```

> If `GUILD_ID` is set, commands register instantly for that guild.  
> Without `GUILD_ID`, global commands take up to 1 hour to propagate.

---

## 🖥️ Hosting — Local Machine

```bash
# Install Python 3.10+
# https://www.python.org/downloads/

# Set up project
cd poolfolio-python
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env

# Run
python bot.py
```

To keep it running in background on Linux/macOS:
```bash
# Option 1: screen
screen -S poolfolio
python bot.py
# Detach: Ctrl+A then D
# Reattach: screen -r poolfolio

# Option 2: nohup
nohup python bot.py &
```

---

## ☁️ Hosting — Oracle Cloud VPS (Ubuntu)

### 1. Connect to your VPS
```bash
ssh ubuntu@<your-vps-ip>
```

### 2. Install Python 3.10+
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv git
python3 --version   # Should be 3.10+
```

### 3. Upload your project
```bash
# On your local machine:
scp -r ./poolfolio-python ubuntu@<your-vps-ip>:~/

# Or clone from GitHub:
git clone https://github.com/yourusername/poolfolio-python.git
```

### 4. Set up virtual environment
```bash
cd ~/poolfolio-python
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 5. Configure environment
```bash
cp .env.example .env
nano .env   # Fill in BOT_TOKEN, CLIENT_ID, GUILD_ID
```

### 6. Test the bot
```bash
python bot.py
# Ctrl+C to stop after confirming it starts correctly
```

### 7a. Run with systemd (recommended for production)

```bash
# Copy service file
sudo cp poolfolio.service /etc/systemd/system/

# Edit if your username or path differs
sudo nano /etc/systemd/system/poolfolio.service

# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable poolfolio
sudo systemctl start poolfolio

# Check status
sudo systemctl status poolfolio
```

Useful systemd commands:
```bash
sudo systemctl restart poolfolio    # Restart bot
sudo systemctl stop poolfolio       # Stop bot
sudo journalctl -u poolfolio -f     # View live logs
sudo journalctl -u poolfolio -n 100 # View last 100 log lines
```

### 7b. Run with screen (simpler alternative)
```bash
sudo apt install screen -y
screen -S poolfolio
source venv/bin/activate
python bot.py
# Detach: Ctrl+A then D
# Reattach: screen -r poolfolio
```

### 8. Open firewall (if needed)
```bash
sudo ufw allow ssh
sudo ufw enable
```

---

## 🛠️ Using /setup

> Requires **Manage Server** permission.

Run `/setup` to open the interactive setup panel. You'll see buttons for:

| Button | Action |
|---|---|
| 📌 Set Channel | Select the portfolio channel |
| ➕ Add Field | Add a new portfolio field |
| 🗑️ Remove Field | Remove an existing field |
| 🔒 Whitelist Roles | Set roles that bypass message deletion |
| 🔄 Clear All Fields | Remove all configured fields |

### Adding a Field
When you click **Add Field**, a modal will ask for:
- **Field Label** — Display name (e.g. `Name`, `Age`, `Country`)
- **Field Type** — `text` or `number`
- **Required** — `yes` or `no`

### Example Field Configuration
```
Name     | text   | required
Age      | number | required
Country  | text   | required
Language | text   | optional
Bio      | text   | optional
```

---

## 📝 Using /portfolio

1. Run `/portfolio` in any channel
2. Click **📝 Fill in Page 1/N** to open the first modal
3. Fill in each modal page (up to 5 fields per page)
4. If you have more than 5 fields, additional pages appear automatically
5. After completing all fields, your portfolio is published to the portfolio channel

**Behavior:**
- If you already have a portfolio, it is replaced with your new one
- The instruction message is always kept at the bottom of the channel
- Non-portfolio messages in the portfolio channel are automatically deleted

---

## 🔒 Channel Control

- Only bot messages are allowed in the portfolio channel
- Any message from a user (not whitelisted) is instantly deleted
- The deleted user receives a DM explaining why

---

## ✅ Validation Rules

- `number` fields reject non-numeric input
- Required fields cannot be submitted empty
- Field values are limited to 500 characters

---

## 🐛 Troubleshooting

| Problem | Solution |
|---|---|
| Commands don't appear | Set `GUILD_ID` for instant registration, or wait up to 1 hour for global |
| Bot can't delete messages | Ensure bot has `Manage Messages` permission in the portfolio channel |
| `MESSAGE_CONTENT` error | Enable the intent in Discord Developer Portal → Bot |
| `ImportError` for aiosqlite | Run `pip install -r requirements.txt` in your activated venv |
| Bot crashes on startup | Check `.env` values are correct; check logs with `journalctl -u poolfolio -f` |
| Permission denied on systemd | Check `User=` in `poolfolio.service` matches your actual Linux username |
