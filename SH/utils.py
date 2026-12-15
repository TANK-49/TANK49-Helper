from __future__ import annotations

from datetime import datetime, UTC, timedelta
import asqlite as sql
from string import ascii_letters, digits
import random
from collections import OrderedDict
from pathlib import Path
import random
import os
import json
from dotenv import load_dotenv
load_dotenv()


from typing import Any, Generator, Iterable, TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Sequence
    from discord import User, Member, Thread, ForumTag

DB_PATH = str(Path(__file__).parent / 'database' / 'data.db')

QUESTA_TAG_ID = int(os.getenv("QUESTA_TAG_ID"))
BADGEIFY_TAG_ID = int(os.getenv("BADGEIFY_TAG_ID"))
SWAPIRE_TAG_ID = int(os.getenv("SWAPIRE_TAG_ID"))

PRODUCT_TAG_IDS = (QUESTA_TAG_ID, BADGEIFY_TAG_ID, SWAPIRE_TAG_ID)


def get_applied_product_tags(post: Thread) -> list[ForumTag]:
    """
    Returns the product forum tags (Questa, Badgeify, Swapire) currently applied
    to a support post. Used to preserve product tags when state tags change.
    """
    return [post.parent.get_tag(tag_id) for tag_id in PRODUCT_TAG_IDS if tag_id in post._applied_tags]


def detect_product_tag_id(content: str) -> int | None:
    """
    Returns the product tag ID (Questa, Badgeify or Swapire) matching a product name
    mentioned in ``content``. Returns ``None`` if none or more than one is mentioned.
    """
    matches = [tag_id for word, tag_id in (("badgeify", BADGEIFY_TAG_ID), ("swapire", SWAPIRE_TAG_ID), ("questa", QUESTA_TAG_ID)) if word in content.casefold()]
    return matches[0] if len(matches) == 1 else None

# other functions

async def setup_db():
    """  
    Called once whenever the bot is turned on (in setup_hook)
    Creates DB tables
    """
    async with sql.connect(DB_PATH) as conn: 
        async with conn.cursor() as cu:
            await cu.execute("CREATE TABLE IF NOT EXISTS reminder_waiting(post_id INTEGER PRIMARY KEY NOT NULL, timestamp INTEGER NOT NULL)")
            await cu.execute("CREATE TABLE IF NOT EXISTS locked_channels_permissions(channel_id INTEGER PRIMARY KEY NOT NULL, allow BIGINT, deny BIGINT)")
            await cu.execute("CREATE TABLE IF NOT EXISTS tags(name TEXT UNIQUE NOT NULL, content TEXT NULL, creator_id INTEGER NOT NULL, created_ts INTEGER, uses INTEGER NOT NULL DEFAULT 0)")
            await cu.execute("CREATE TABLE IF NOT EXISTS rtdr_posts(post_id INTEGER PRIMARY KEY NOT NULL, owner_id INTEGER NOT NULL)")
            await cu.execute("CREATE TABLE IF NOT EXISTS epi_state(key TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL)")
            await conn.commit()

def generate_random_id() -> str:
    """  
    Generates a random 6 letter id made of letters (lower and upper case) and numbers.
    """
    characters = ascii_letters + digits
    return ''.join(random.choice(characters) for _ in range(6))

def check_time_more_than(timestamp: float, to_compare: timedelta) -> bool:
    """  
    Check if the given timestamp is older than to_compare(e.g 1d) ago
    """
    timestamp_dt = datetime.fromtimestamp(timestamp, UTC)

    return timestamp_dt + to_compare <  datetime.now(UTC)

def format_list(items: Sequence, conjunction: str = "or") -> str:
    return ", ".join(items[:-1]) + f" {conjunction} " + items[-1]

def format_recommended_by(user: User | Member) -> str:
    """
    Formats the 'recommended by' footer used by messages with cv2.
    """
    return f"-# Recommended by [@{user.name}](https://discord.com/users/{user.id})"


def str_to_timedelta(duration: str) -> timedelta:
    td = timedelta()
    duration_list = duration.replace(" ", "").split(",")
    for duration in duration_list:
        if duration.endswith("s"):
            new_time = duration.rstrip("s")
            td += timedelta(seconds=float(new_time))
        elif duration.endswith("sec"):
            new_time = duration.rstrip("sec")
            td += timedelta(seconds=float(new_time))

        elif duration.endswith("m"):
            new_time = duration.rstrip("m")
            td += timedelta(minutes=float(new_time))
        elif duration.endswith("min"):
            new_time = duration.rstrip("min")
            td += timedelta(minutes=float(new_time))

        elif duration.endswith("h"):
            new_time = duration.rstrip("h")
            td += timedelta(hours=float(new_time))
        elif duration.endswith("hour"):
            new_time = duration.rstrip("hour")
            td += timedelta(hours=float(new_time))

        elif duration.endswith("d"):
            new_time = duration.rstrip("d")
            td += timedelta(days=float(new_time))
        elif duration.endswith("day"):
            new_time = duration.rstrip("day")
            td += timedelta(days=float(new_time))

        else:
            raise ValueError(f"`{duration}` is invalid!")
    return td


def format_mentions(user_ids: Iterable[int]) -> Generator[str]:
    """
    Yields mentions formatted. (E.g: '<@123>, <@456>')
    """
    mentions: list[str] = []
    total_length = 0
    for user_id in user_ids:
        mention_fmt = f"<@{user_id}>"
        mention_fmt_len = len(mention_fmt) + 2 # + 2 to include ', '
        if (total_length + mention_fmt_len) > 2000:
            yield ", ".join(mentions)
            total_length = 0
            mentions.clear()

        mentions.append(mention_fmt)
        total_length += mention_fmt_len

    if mentions:
        yield ", ".join(mentions)



class MaxCache:
    """
    A custom cache that acts as a set/dict with a max size.
    When the max size is reached upon adding new a item, the oldest item in the cache is removed.
    """
    __slots__ = ('_cache', 'max_size')
    
    def __init__(self, max_size: int) -> None:
        self._cache = OrderedDict()
        self.max_size = max_size

    def __str__(self) -> str:
        return str(self._cache)

    def __repr__(self) -> str:
        return repr(self._cache)

    def __len__(self) -> int:
        return len(self._cache)

    def __bool__(self) -> bool:
        return bool(self._cache)

    def __contains__(self, item) -> bool:
        return item in self._cache

    
    # dict-like functions
    def __setitem__(self, key, value) -> None:
        if key in self._cache:
            self._cache.move_to_end(key)
            self._cache[key] = value
            return

        if len(self) == self.max_size:
            self._cache.popitem(last=False)

        self._cache[key] = value

    def __getitem__(self, key) -> Any:
        return self._cache[key]

    def get(self, key, default = None) -> Any:
        return self._cache.get(key, default)

    def pop(self, key, default = None) -> Any:
        return self._cache.pop(key, default)


    def popitem(self, last: bool = True) -> Any:
        return self._cache.popitem(last)


    # set-like functions
    def add(self, key) -> None:
        """Add to the cache with the value as ``None``"""
        self.__setitem__(key, None)

    def remove(self, key) -> None:
        """Remove element elem from the cache. Raises :exec:`KeyError` if elem is not contained in the cache."""
        del self._cache[key]

    def discard(self, key) -> None:
        """Remove element elem from the cache if it is present."""
        self._cache.pop(key, None)


def sql_to_dict(sql_results: list[tuple]) -> dict[str, Any]:
    """Formats a sql.Row into dict"""

    possible_queries = ('post_id', 'timestamp', 'user_id', 'channel_id', 'allow', 'deny', 'name', 'content', 'uses', 'creator_id', 'created_ts') #All the possible queries in all the tables
    data: dict[str, Any] = {}
    for row in sql_results: # fetchall() returns a list of tuples, so we loop through the list
        for query in possible_queries: 
            try:
                value = row[query] # Try to fetch the value from the row
            except IndexError:
                continue
            if query in data: # For example 'SELECT user_id FROM epi_users', it will make user_id a list
                if not isinstance(data[query], list):
                    data[query] = [data[query]] if query in data else []
                data[query].append(value)
            else:
                data[query] = value
                
    return data

async def execute_sql(cmd: str) -> dict[str, Any] | Exception:
    """  
    Execute the given sql command and return the result or None if there is no result, if an error was raised when executing the sql command it will be returned
    """
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            try:
                await cu.execute(cmd)
            except Exception as e: # could be an invalid command or any other sql error
                return e
            await conn.commit()
            result = await cu.fetchall()
            return sql_to_dict(result)


# reminders-redone

async def save_post_as_pending(post_id: int, timestamp: int) -> None:
    """  
    Adds the given post id with timestamp of 24 hours to the future (now + 24 hours)
    to pending table in db
    """
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            await cu.execute("INSERT INTO pending_posts (post_id, timestamp) VALUES (?, ?)", (post_id, timestamp))
            await conn.commit()

async def get_pending_posts_data():
    """
    returns the id and timestamp of all pending posts
    """
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            await cu.execute('SELECT * FROM pending_posts')
            return await cu.fetchall()

# reminders redone- reminder_waiting

async def get_waiting_posts() -> list[int]:
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            await cu.execute("SELECT post_id FROM reminder_waiting")
            result = await cu.fetchall()
            if result:
                return [row['post_id'] for row in result]
            else:
                return []

async def remove_post_from_waiting(post_id: int) -> None:
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            await cu.execute("DELETE FROM reminder_waiting WHERE post_id=?", (post_id,))
            await conn.commit()

async def add_post_to_waiting(post_id: int, timestamp: int | None = None) -> None:
    if timestamp is None: 
        timestamp = int(datetime.now(UTC).timestamp())
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            await cu.execute("INSERT INTO reminder_waiting (post_id, timestamp) VALUES (?, ?)", (post_id, timestamp,))
            await conn.commit()

async def get_waiting_posts_data():
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            await cu.execute("SELECT * FROM reminder_waiting")
            return await cu.fetchall()

# epi - locked channel permissions

async def save_channel_permissions(channel_id: int, allow: int, deny: int) -> None:
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            await cu.execute("INSERT INTO locked_channels_permissions (channel_id, allow, deny) VALUES (?, ?, ?)", (channel_id, allow, deny,))
            await conn.commit()

async def get_channel_permissions(channel_id: int) -> tuple[int, int]:
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            await cu.execute("SELECT allow, deny FROM locked_channels_permissions WHERE channel_id=?", (channel_id,))
            return await cu.fetchone()

async def get_locked_channels() -> list[int]:
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            await cu.execute("SELECT channel_id FROM locked_channels_permissions")
            result = await cu.fetchall()
            if result:
                return [row['channel_id'] for row in result]
            return []

async def delete_channel_permissions(channel_id: int) -> None:
    async with sql.connect(DB_PATH) as conn:
        async with conn.cursor() as cu:
            await cu.execute("DELETE FROM locked_channels_permissions WHERE channel_id=?", (channel_id,))
            await conn.commit()

# Tags

async def check_tag_exists(name: str) -> bool:
    async with sql.connect(DB_PATH) as conn:
        result = await conn.fetchone("SELECT content FROM tags WHERE name=?", (name,))
        return bool(result)

async def save_tag( name: str, content: str, creator_id: int):
    async with sql.connect(DB_PATH) as conn:
        await conn.execute("INSERT INTO tags (name, content, creator_id, created_ts) VALUES (?, ?, ?, ?)", 
                           (name, content, creator_id, round(datetime.now(UTC).timestamp())))
        await conn.commit()

async def get_tag_content(name: str) -> str | None:
    async with sql.connect(DB_PATH) as conn:
        result = await conn.fetchone("SELECT content FROM tags WHERE name=?", (name,))
        if result:
            return result['content']

        return None
    
async def increment_tag_uses(name: str) -> None:
    async with sql.connect(DB_PATH) as conn:
        await conn.execute("UPDATE tags SET uses=uses+1 WHERE name=?", (name, ))
        await conn.commit()

async def get_tag_data(name: str) -> dict[str, Any] | None:
    async with sql.connect(DB_PATH) as conn:
        result = await conn.fetchone("SELECT * FROM tags WHERE name=?", (name, ))
        if result:
            return result # type: ignore
        return None

async def update_tag_name(original_name: str, new_name: str):
    async with sql.connect(DB_PATH) as conn:
        await conn.execute("UPDATE tags SET name=? WHERE name=?", (new_name, original_name))
        await conn.commit()

async def update_tag_content(name: str, content: str):
    async with sql.connect(DB_PATH) as conn:
        await conn.execute("UPDATE tags SET content=? WHERE name=?", (content, name))
        await conn.commit()

async def get_most_used_tags() -> list[str]:
    """  
    Returns the most used tags, max 100
    """
    async with sql.connect(DB_PATH) as conn:
        result = await conn.fetchall("SELECT name FROM tags ORDER BY uses LIMIT 100")
        return [tag['name'] for tag in result]

async def delete_tag(name: str):
    async with sql.connect(DB_PATH) as conn:
        await conn.execute("DELETE FROM tags WHERE name=?", (name,))
        await conn.commit()


# RTDR posts

async def save_rtdr_post(post_id: int, owner_id: int) -> None:
    async with sql.connect(DB_PATH) as conn:
        await conn.execute("INSERT INTO rtdr_posts (post_id, owner_id) VALUES (?, ?) ON CONFLICT(post_id) DO UPDATE SET owner_id=?", (post_id, owner_id, owner_id))
        await conn.commit()

async def delete_rtdr_post(post_id: int) -> None:
    async with sql.connect(DB_PATH) as conn:
        await conn.execute("DELETE FROM rtdr_posts WHERE post_id=?", (post_id,))
        await conn.commit()

async def delete_all_rtdr_posts() -> None:
    async with sql.connect(DB_PATH) as conn:
        await conn.execute("DELETE FROM rtdr_posts")
        await conn.commit()

async def fetch_rtdr_posts() -> dict[int, int]:
    async with sql.connect(DB_PATH) as conn:
        results = await conn.fetchall("SELECT post_id, owner_id FROM rtdr_posts")
        return {row['post_id']: row['owner_id'] for row in results}


# EPI state

async def save_epi_data(data: dict) -> None:
    async with sql.connect(DB_PATH) as conn:
        await conn.execute("INSERT INTO epi_state (key, value) VALUES ('data', ?) ON CONFLICT(key) DO UPDATE SET value=?", (json.dumps(data), json.dumps(data)))
        await conn.commit()

async def clear_epi_data() -> None:
    async with sql.connect(DB_PATH) as conn:
        await conn.execute("DELETE FROM epi_state WHERE key='data'")
        await conn.commit()

async def fetch_epi_data() -> dict:
    async with sql.connect(DB_PATH) as conn:
        row = await conn.fetchone("SELECT value FROM epi_state WHERE key='data'")
        if row:
            return json.loads(row['value'])
        return {}
