import os
import re
import logging
import requests
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN")

# Free exchange rate API, no key required
API_URL = "https://open.er-api.com/v6/latest/{base}"


def get_rate(base: str, target: str):
    """Fetch conversion rate from base currency to target currency."""
    base = base.upper()
    target = target.upper()
    resp = requests.get(API_URL.format(base=base), timeout=10)
    resp.raise_for_status()
    data = resp.json()
    if data.get("result") != "success":
        raise ValueError("Could not fetch exchange rates. Check the currency code.")
    rates = data.get("rates", {})
    if target not in rates:
        raise ValueError(f"Currency code '{target}' not recognized.")
    return rates[target]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "👋 Welcome to *FXConvertNG* — your quick currency converter!\n\n"
        "Convert any world currency to Naira (or any other currency) instantly.\n\n"
        "*How to use:*\n"
        "`/convert 100 USD NGN` — convert 100 USD to NGN\n"
        "Or just type: `100 USD to NGN`\n\n"
        "If you don't specify a target currency, I'll default to NGN.\n"
        "Example: `/convert 50 EUR` → converts 50 EUR to NGN"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)


async def convert_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text(
            "Usage: /convert <amount> <from_currency> [to_currency]\n"
            "Example: /convert 100 USD NGN"
        )
        return
    await handle_conversion(update, args)


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    match = re.match(
        r"^\s*([\d,.]+)\s*([a-zA-Z]{3})\s*(?:to)?\s*([a-zA-Z]{3})?\s*$", text
    )
    if not match:
        await update.message.reply_text(
            "I didn't understand that. Try: `100 USD to NGN` or use /convert",
            parse_mode="Markdown",
        )
        return
    amount, from_cur, to_cur = match.groups()
    args = [amount, from_cur] + ([to_cur] if to_cur else [])
    await handle_conversion(update, args)


async def handle_conversion(update: Update, args):
    try:
        amount_str = args[0].replace(",", "")
        amount = float(amount_str)
        from_cur = args[1].upper()
        to_cur = args[2].upper() if len(args) > 2 else "NGN"
    except (ValueError, IndexError):
        await update.message.reply_text(
            "Please provide a valid amount and currency code.\n"
            "Example: /convert 100 USD NGN"
        )
        return

    try:
        rate = get_rate(from_cur, to_cur)
        converted = amount * rate
        await update.message.reply_text(
            f"💱 {amount:,.2f} {from_cur} = *{converted:,.2f} {to_cur}*\n"
            f"(Rate: 1 {from_cur} = {rate:,.4f} {to_cur})",
            parse_mode="Markdown",
        )
    except ValueError as e:
        await update.message.reply_text(f"⚠️ {str(e)}")
    except requests.RequestException:
        await update.message.reply_text(
            "⚠️ Couldn't reach the exchange rate service right now. Try again shortly."
        )


def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN environment variable not set. Add it in Railway's Variables tab."
        )

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("convert", convert_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("Bot starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
