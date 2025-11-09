from __future__ import annotations

from typing import Dict, Optional

from aiogram import Bot, types


def serialize_message(message: types.Message) -> Optional[Dict[str, any]]:
    if message.text:
        return {"type": "text", "text": message.text}
    if message.photo:
        photo = message.photo[-1]
        return {
            "type": "photo",
            "file_id": photo.file_id,
            "caption": message.caption or "",
        }
    if message.document:
        return {
            "type": "document",
            "file_id": message.document.file_id,
            "caption": message.caption or "",
            "file_name": message.document.file_name,
        }
    if message.video:
        return {
            "type": "video",
            "file_id": message.video.file_id,
            "caption": message.caption or "",
        }
    if message.audio:
        return {
            "type": "audio",
            "file_id": message.audio.file_id,
            "caption": message.caption or "",
        }
    if message.voice:
        return {
            "type": "voice",
            "file_id": message.voice.file_id,
            "caption": message.caption or "",
        }
    if message.video_note:
        return {
            "type": "video_note",
            "file_id": message.video_note.file_id,
        }
    if message.sticker:
        return {
            "type": "sticker",
            "file_id": message.sticker.file_id,
        }
    return None


async def send_payload(bot: Bot, chat_id: int, payload: Dict[str, any]) -> None:
    payload_type = payload.get("type")
    if payload_type == "text":
        await bot.send_message(chat_id, payload.get("text", ""))
    elif payload_type == "photo":
        await bot.send_photo(
            chat_id,
            payload.get("file_id"),
            caption=payload.get("caption") or None,
        )
    elif payload_type == "document":
        await bot.send_document(
            chat_id,
            payload.get("file_id"),
            caption=payload.get("caption") or None,
        )
    elif payload_type == "video":
        await bot.send_video(
            chat_id,
            payload.get("file_id"),
            caption=payload.get("caption") or None,
        )
    elif payload_type == "audio":
        await bot.send_audio(
            chat_id,
            payload.get("file_id"),
            caption=payload.get("caption") or None,
        )
    elif payload_type == "voice":
        await bot.send_voice(
            chat_id,
            payload.get("file_id"),
            caption=payload.get("caption") or None,
        )
    elif payload_type == "video_note":
        await bot.send_video_note(chat_id, payload.get("file_id"))
    elif payload_type == "sticker":
        await bot.send_sticker(chat_id, payload.get("file_id"))
    else:
        await bot.send_message(chat_id, "Не удалось доставить товар: неизвестный формат.")
