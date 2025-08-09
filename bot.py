import discord
from discord.ext import commands
import anthropic
import os
from dotenv import load_dotenv
import asyncio
from datetime import datetime, timedelta
import re

# Load environment variables
load_dotenv()

# Configuration
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
ANTHROPIC_API_KEY = os.getenv('ANTHROPIC_API_KEY')
OWNER_USER_ID = os.getenv('OWNER_USER_ID')

# Initialize Anthropic client (will be set in on_ready)
anthropic_client = None

# Bot setup with message content intent
intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.guild_messages = True

bot = commands.Bot(command_prefix='!', intents=intents)

def load_instructions():
    """Load custom instructions from file"""
    try:
        with open('instructions.txt', 'r') as f:
            return f.read().strip()
    except FileNotFoundError:
        return "You are Claude, a helpful AI assistant integrated into Discord. Respond helpfully when mentioned."

async def get_channel_history(channel, days_back=7, limit=100):
    """Get recent message history from a channel"""
    try:
        after_date = datetime.utcnow() - timedelta(days=days_back)
        messages = []
        
        async for message in channel.history(limit=limit, after=after_date, oldest_first=True):
            if not message.author.bot:  # Skip bot messages
                timestamp = message.created_at.strftime("%Y-%m-%d %H:%M")
                messages.append(f"[{timestamp}] {message.author.display_name}: {message.content}")
        
        return messages
    except Exception as e:
        print(f"Error fetching history from {channel.name}: {e}")
        return []

async def search_messages_by_date(guild, target_date, limit=50):
    """Search for messages from a specific date across all channels"""
    try:
        # Parse date string (assuming YYYY-MM-DD format)
        if isinstance(target_date, str):
            target_date = datetime.strptime(target_date, "%Y-%m-%d").date()
        
        messages = []
        for channel in guild.text_channels:
            try:
                async for message in channel.history(limit=limit):
                    if message.created_at.date() == target_date and not message.author.bot:
                        timestamp = message.created_at.strftime("%H:%M")
                        messages.append(f"#{channel.name} [{timestamp}] {message.author.display_name}: {message.content}")
            except discord.Forbidden:
                continue  # Skip channels we can't access
        
        return sorted(messages)
    except Exception as e:
        print(f"Error searching messages by date: {e}")
        return []

async def get_channel_messages(guild, channel_name, days_back=30, limit=200):
    """Get messages from a specific channel by name"""
    try:
        channel = discord.utils.get(guild.text_channels, name=channel_name)
        if not channel:
            print(f"Channel #{channel_name} not found. Available channels: {[c.name for c in guild.text_channels]}")
            return []
        
        print(f"Reading messages from #{channel_name}")
        return await get_channel_history(channel, days_back, limit)
    except discord.Forbidden:
        print(f"No permission to read #{channel_name}")
        return []
    except Exception as e:
        print(f"Error getting messages from #{channel_name}: {e}")
        return []

async def build_context(message, user_query):
    """Build context for Claude based on the user's query"""
    guild = message.guild
    context_parts = []
    
    # Parse the query to understand what context is needed
    query_lower = user_query.lower()
    
    # Check if asking about specific date
    date_match = re.search(r'(\d{4}-\d{2}-\d{2})', user_query)
    if date_match or 'date' in query_lower or 'day' in query_lower:
        if date_match:
            date_str = date_match.group(1)
            messages = await search_messages_by_date(guild, date_str)
            if messages:
                context_parts.append(f"Messages from {date_str}:\n" + "\n".join(messages[:20]))
    
    # Check if asking about specific channels or topics
    channel_keywords = {
        '☑️｜todos': ['todo', 'task', 'goal'],
        '💼｜work': ['work', 'job', 'career', 'frustration', 'professional'],
        '👾｜coding': ['coding', 'programming', 'technical', 'development', 'project'],
        '🏋️‍♂️｜fitness': ['fitness', 'workout', 'health', 'exercise', 'physical'],
        '📚｜reading': ['reading', 'book', 'article', 'reflection'],
        '🗓️｜daily': ['daily', 'journal', 'entry', 'update'],
        '🔒｜random': ['random', 'venting', 'weird'],
        '💡｜ideas': ['idea', 'creative', 'explore', 'future'],
        '🍛｜food': ['food', 'recipe', 'meal', 'cooking', 'grocery'],
        '💬｜general': ['general', 'thought', 'musing']
    }
    
    # Look for channel mentions or related keywords
    for channel_name, keywords in channel_keywords.items():
        if f'#{channel_name}' in query_lower or any(keyword in query_lower for keyword in keywords):
            channel_messages = await get_channel_messages(guild, channel_name)
            if channel_messages:
                context_parts.append(f"Recent messages from #{channel_name}:\n" + "\n".join(channel_messages[:15]))
                break  # Only get one channel at a time to avoid too much context
    
    # If no specific context found, get recent messages from current channel
    if not context_parts:
        recent_messages = await get_channel_history(message.channel, days_back=3, limit=10)
        if recent_messages:
            context_parts.append("Recent conversation context:\n" + "\n".join(recent_messages))
    
    return "\n\n".join(context_parts)

@bot.event
async def on_ready():
    global anthropic_client
    anthropic_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    print(f'{bot.user} has connected to Discord!')
    print(f'Bot is in {len(bot.guilds)} guilds')

@bot.event
async def on_message(message):
    # Don't respond to our own messages
    if message.author == bot.user:
        return
    
    # Only respond when the bot is mentioned
    if bot.user.mentioned_in(message):
        try:
            # Get the message content without the mention
            user_query = message.content
            for mention in message.mentions:
                if mention == bot.user:
                    user_query = user_query.replace(f'<@{mention.id}>', '').strip()
                    user_query = user_query.replace(f'<@!{mention.id}>', '').strip()
            
            if not user_query:
                await message.reply("You mentioned me but didn't ask anything! How can I help?")
                return
            
            # Show typing indicator
            async with message.channel.typing():
                # Build context based on the query
                context = await build_context(message, user_query)
                
                # Load instructions
                instructions = load_instructions()
                
                # Build the prompt for Claude
                system_prompt = f"{instructions}\n\nServer Context:\n{context}" if context else instructions
                
                # Call Claude API
                response = anthropic_client.messages.create(
                    model="claude-3-5-sonnet-20241022",
                    max_tokens=1000,
                    system=system_prompt,
                    messages=[
                        {"role": "user", "content": user_query}
                    ]
                )
                
                # Send response
                response_text = response.content[0].text
                
                # Split long responses if needed (Discord has 2000 char limit)
                if len(response_text) > 2000:
                    for i in range(0, len(response_text), 2000):
                        await message.reply(response_text[i:i+2000])
                else:
                    await message.reply(response_text)
                    
        except Exception as e:
            print(f"Error processing message: {e}")
            await message.reply("Sorry, I encountered an error processing your request.")
    
    # Process other commands
    await bot.process_commands(message)

# Run the bot
if __name__ == "__main__":
    if not DISCORD_TOKEN or not ANTHROPIC_API_KEY:
        print("Error: Please set DISCORD_TOKEN and ANTHROPIC_API_KEY in your .env file")
    else:
        bot.run(DISCORD_TOKEN)
