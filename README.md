# Claude Discord Bot

A Discord bot that acts as Claude and responds to mentions, with access to server history for context-aware responses.

## Features

- Responds only when mentioned (@bot)
- Reads message history for context
- Customizable instructions via `instructions.txt`
- Smart context building based on queries:
  - Date-specific searches (e.g., "What was I talking about on 2024-01-15")
  - Channel-specific queries (#todo, #work channels)
  - Recent conversation context

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Create Discord Bot:**
   - Go to https://discord.com/developers/applications
   - Create a new application
   - Go to "Bot" section and create a bot
   - Copy the bot token

3. **Get Anthropic API Key:**
   - Go to https://console.anthropic.com/
   - Create an API key

4. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env and add your tokens
   ```

5. **Invite bot to your server:**
   - In Discord Developer Portal, go to OAuth2 > URL Generator
   - Select scopes: `bot`
   - Select permissions: `Send Messages`, `Read Message History`, `Read Messages/View Channels`
   - Use the generated URL to invite the bot

6. **Run the bot:**
   ```bash
   python bot.py
   ```

## Usage

- Mention the bot in any message: `@YourBot what are my todos?`
- The bot will analyze your query and provide relevant context
- Customize behavior by editing `instructions.txt`

## Example Queries

- `@bot What was I talking about on 2024-01-15?`
- `@bot What are my current todos from #todo channel?`
- `@bot What are my biggest frustrations based on #work channel?`
- `@bot Summarize my recent thoughts`

## Configuration

Edit `instructions.txt` to customize the bot's personality and behavior.