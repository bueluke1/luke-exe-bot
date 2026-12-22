"""Casino blackjack on a red felt table.

House rules (printed on the felt):
  - 6-deck shoe, reshuffled after ~75% is dealt
  - Blackjack pays 3:2, insurance pays 2:1
  - Dealer stands on all 17s and peeks for blackjack
  - Double on any first two cards, split up to 4 hands, split aces get one card
  - Late surrender gives back half your bet

Your bet comes out of your wallet when the hand starts, so the same cash can't
be used on two tables at once. If you walk away, the hand stands automatically.
"""

import asyncio
import io
import json
import os
import random
from pathlib import Path
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ECON_FILE = "moderation_data.json"
MIN_BET = 10
MAX_BET = 10_000_000
DECKS = 6
RESHUFFLE_AT = 0.25            # reshuffle when a quarter of the shoe is left
TURN_TIMEOUT = 120

RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = ["S", "H", "D", "C"]
RED_SUITS = {"H", "D"}

# ---------------------------------------------------------------- fonts

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_font_cache: dict = {}


def font(size: int, serif: bool = False) -> ImageFont.FreeTypeFont:
    key = (size, serif)
    if key in _font_cache:
        return _font_cache[key]
    names = (["DejaVuSerif-Bold.ttf", "georgiab.ttf", "timesbd.ttf"] if serif
             else ["DejaVuSans-Bold.ttf", "arialbd.ttf", "segoeuib.ttf"])
    candidates = [FONT_DIR / n for n in names] + names + [f"/usr/share/fonts/truetype/dejavu/{names[0]}"]
    f = None
    for c in candidates:
        try:
            f = ImageFont.truetype(str(c), size)
            break
        except OSError:
            continue
    if f is None:
        f = ImageFont.load_default(size=size)
    _font_cache[key] = f
    return f


# ---------------------------------------------------------------- cards

def card_value(rank: str) -> int:
    if rank == "A":
        return 11
    if rank in ("J", "Q", "K"):
        return 10
    return int(rank)


def hand_total(cards) -> tuple[int, bool]:
    """Best total and whether it's soft (an ace still counting as 11)."""
    total = sum(card_value(r) for r, _ in cards)
    aces = sum(1 for r, _ in cards if r == "A")
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total, aces > 0


def is_blackjack(cards) -> bool:
    return len(cards) == 2 and hand_total(cards)[0] == 21


class Shoe:
    def __init__(self):
        self.cards: list = []
        self.shuffle()

    def shuffle(self):
        self.cards = [(r, s) for _ in range(DECKS) for r in RANKS for s in SUITS]
        random.shuffle(self.cards)

    def needs_shuffle(self) -> bool:
        return len(self.cards) < DECKS * 52 * RESHUFFLE_AT

    def draw(self):
        if not self.cards:
            self.shuffle()
        return self.cards.pop()


# ---------------------------------------------------------------- drawing

FELT = (128, 10, 22)
FELT_DARK = (62, 3, 10)
GOLD = (222, 186, 92)
GOLD_DARK = (150, 115, 40)
CREAM = (250, 246, 236)
CARD_W, CARD_H = 104, 148
W, H = 1000, 640


def draw_suit(d: ImageDraw.ImageDraw, suit: str, cx: float, cy: float, s: float, color):
    """Suit symbols drawn as shapes, so they look the same on every computer."""
    if suit == "D":
        d.polygon([(cx, cy - s), (cx + s * 0.72, cy), (cx, cy + s), (cx - s * 0.72, cy)], fill=color)
    elif suit == "H":
        r = s * 0.5
        d.ellipse([cx - s, cy - s * 0.75, cx - s + 2 * r, cy - s * 0.75 + 2 * r], fill=color)
        d.ellipse([cx, cy - s * 0.75, cx + 2 * r, cy - s * 0.75 + 2 * r], fill=color)
        d.polygon([(cx - s * 0.98, cy - s * 0.12), (cx + s * 0.98, cy - s * 0.12), (cx, cy + s)], fill=color)
    elif suit == "S":
        r = s * 0.5
        d.ellipse([cx - s, cy - s * 0.25, cx - s + 2 * r, cy - s * 0.25 + 2 * r], fill=color)
        d.ellipse([cx, cy - s * 0.25, cx + 2 * r, cy - s * 0.25 + 2 * r], fill=color)
        d.polygon([(cx - s * 0.98, cy + s * 0.12), (cx + s * 0.98, cy + s * 0.12), (cx, cy - s)], fill=color)
        d.polygon([(cx, cy + s * 0.2), (cx - s * 0.4, cy + s), (cx + s * 0.4, cy + s)], fill=color)
    else:  # clubs
        r = s * 0.42
        for ox, oy in ((0, -0.48), (-0.5, 0.12), (0.5, 0.12)):
            x, y = cx + ox * s, cy + oy * s
            d.ellipse([x - r, y - r, x + r, y + r], fill=color)
        d.polygon([(cx, cy), (cx - s * 0.38, cy + s), (cx + s * 0.38, cy + s)], fill=color)


def render_card(card, hidden: bool = False) -> Image.Image:
    scale = 2  # draw big, then shrink, for smooth edges
    w, h = CARD_W * scale, CARD_H * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=18 * scale // 2, fill=CREAM, outline=(205, 198, 182), width=3)
    if hidden:
        d.rounded_rectangle([10, 10, w - 11, h - 11], radius=14, fill=(120, 8, 20))
        d.rounded_rectangle([18, 18, w - 19, h - 19], radius=10, outline=GOLD, width=4)
        step = 22
        for x in range(-h, w, step):
            d.line([(x, 18), (x + h, 18 + h)], fill=(150, 20, 34), width=3)
            d.line([(x + h, 18), (x, 18 + h)], fill=(150, 20, 34), width=3)
        d.rounded_rectangle([18, 18, w - 19, h - 19], radius=10, outline=GOLD, width=4)
        d.ellipse([w / 2 - 34, h / 2 - 34, w / 2 + 34, h / 2 + 34], fill=(120, 8, 20), outline=GOLD, width=4)
        tw = d.textlength("L", font=font(44, serif=True))
        d.text((w / 2 - tw / 2, h / 2 - 28), "L", font=font(44, serif=True), fill=GOLD)
    else:
        rank, suit = card
        color = (190, 18, 32) if suit in RED_SUITS else (24, 24, 30)
        f = font(40, serif=True)
        d.text((16, 10), rank, font=f, fill=color)
        draw_suit(d, suit, 16 + 18, 82, 16, color)
        # mirrored corner
        corner = Image.new("RGBA", (70, 120), (0, 0, 0, 0))
        cd = ImageDraw.Draw(corner)
        cd.text((4, 0), rank, font=f, fill=color)
        draw_suit(cd, suit, 4 + 18, 72, 16, color)
        corner = corner.rotate(180)
        img.alpha_composite(corner, (w - 74, h - 124))
        draw_suit(d, suit, w / 2, h / 2 + 4, 46 if rank not in ("J", "Q", "K") else 30, color)
        if rank in ("J", "Q", "K"):
            d.rounded_rectangle([w / 2 - 54, h / 2 - 90, w / 2 + 54, h / 2 + 90], radius=10, outline=color, width=3)
            fl = font(54, serif=True)
            tw = d.textlength(rank, font=fl)
            d.text((w / 2 - tw / 2, h / 2 - 84), rank, font=fl, fill=color)
    img = img.resize((CARD_W, CARD_H), Image.LANCZOS)
    # drop shadow
    shadow = Image.new("RGBA", (CARD_W + 16, CARD_H + 16), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([8, 10, CARD_W + 6, CARD_H + 8], radius=10, fill=(0, 0, 0, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(5))
    shadow.alpha_composite(img, (4, 3))
    return shadow


_TABLE_CACHE: dict = {}


def render_felt() -> Image.Image:
    """The empty table. Drawn once and reused."""
    if "felt" in _TABLE_CACHE:
        return _TABLE_CACHE["felt"].copy()
    small = Image.new("RGB", (W // 4, H // 4), FELT)
    # spotlight: brighter in the middle, darker at the edges
    sd = ImageDraw.Draw(small)
    for i in range(40, 0, -1):
        t = i / 40
        col = tuple(int(FELT_DARK[c] + (FELT[c] * 1.18 - FELT_DARK[c]) * (1 - t)) for c in range(3))
        sd.ellipse([W / 8 - t * W / 4.4, H / 7 - t * H / 2.6, W / 8 + t * W / 4.4, H / 7 + t * H / 2.6], fill=col)
    base = small.filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BICUBIC).convert("RGBA")
    # fine felt grain
    noise = Image.effect_noise((W, H), 18).convert("L")
    grain = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    grain.putalpha(noise.point(lambda v: int(v * 0.10)))
    base.alpha_composite(grain)

    d = ImageDraw.Draw(base)
    # padded rail
    d.rounded_rectangle([0, 0, W - 1, H - 1], radius=36, outline=(40, 18, 10), width=22)
    d.rounded_rectangle([20, 20, W - 21, H - 21], radius=24, outline=GOLD, width=3)
    d.rounded_rectangle([28, 28, W - 29, H - 29], radius=20, outline=GOLD_DARK, width=1)

    # printed felt arcs and text
    cx = W / 2
    d.arc([cx - 420, 150, cx + 420, 640], start=200, end=340, fill=GOLD, width=3)
    d.arc([cx - 380, 190, cx + 380, 620], start=205, end=335, fill=GOLD_DARK, width=2)
    title = "BLACKJACK PAYS 3 TO 2"
    f = font(30, serif=True)
    tw = d.textlength(title, font=f)
    d.text((cx - tw / 2, 238), title, font=f, fill=GOLD)
    sub = "DEALER MUST STAND ON ALL 17s  •  INSURANCE PAYS 2 TO 1"
    fs = font(15)
    tw = d.textlength(sub, font=fs)
    d.text((cx - tw / 2, 276), sub, font=fs, fill=(235, 200, 120))
    _TABLE_CACHE["felt"] = base
    return base.copy()


CHIP_COLORS = [  # value, face, stripe
    (5000, (230, 120, 20), (255, 230, 180)),
    (1000, (235, 200, 40), (90, 60, 0)),
    (500, (130, 40, 170), (240, 220, 255)),
    (100, (25, 25, 30), (235, 235, 235)),
    (25, (30, 140, 70), (230, 255, 235)),
    (5, (200, 30, 40), (255, 235, 235)),
]


def chips_for(amount: int, limit: int = 9) -> list:
    out = []
    for value, face, stripe in CHIP_COLORS:
        while amount >= value and len(out) < limit:
            out.append((face, stripe))
            amount -= value
    return out or [CHIP_COLORS[-1][1:]]


def chip_stack(amount: int) -> Image.Image:
    """A stack built from real chip colors: orange $5K, gold $1K, purple $500, black $100..."""
    chips = list(reversed(chips_for(amount)))
    img = Image.new("RGBA", (90, 40 + 8 * len(chips) + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = img.size[1] - 30
    for i, (face, stripe) in enumerate(chips):
        y = base - i * 8
        d.ellipse([8, y, 82, y + 24], fill=tuple(int(c * 0.55) for c in face))
        d.ellipse([8, y - 5, 82, y + 19], fill=face, outline=stripe, width=2)
        for k in range(6):
            x = 14 + k * 11
            d.rectangle([x, y + 3, x + 4, y + 9], fill=stripe)
    return img


def pill(d: ImageDraw.ImageDraw, x: float, y: float, text: str, fill, fg=(255, 255, 255), size=20):
    f = font(size)
    tw = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + tw + 24, y + size + 14], radius=(size + 14) // 2, fill=fill, outline=GOLD, width=2)
    d.text((x + 12, y + 6), text, font=f, fill=fg)


def draw_banner(img: Image.Image, text: str, color=GOLD):
    """Big ribbon across the table: BLACKJACK!, YOU WIN, DEALER WINS..."""
    ribbon = Image.new("RGBA", img.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(ribbon)
    rd.rectangle([0, 214, W, 314], fill=(24, 3, 8, 250))
    rd.line([(0, 214), (W, 214)], fill=GOLD, width=3)
    rd.line([(0, 314), (W, 314)], fill=GOLD, width=3)
    f = font(66, serif=True)
    tw = rd.textlength(text, font=f)
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).text((W / 2 - tw / 2, 222), text, font=f, fill=color + (255,))
    glow = glow.filter(ImageFilter.GaussianBlur(10))
    ribbon.alpha_composite(glow)
    rd.text((W / 2 - tw / 2, 222), text, font=f, fill=color, stroke_width=2, stroke_fill=(60, 30, 0))
    img.alpha_composite(ribbon)


def to_jpeg(img: Image.Image) -> io.BytesIO:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=90)
    buf.seek(0)
    return buf


def render_betting(amount: int, wallet: int, side_pp: int = 0, side_t3: int = 0) -> io.BytesIO:
    img = render_felt()
    d = ImageDraw.Draw(img)
    f = font(40, serif=True)
    t = "PLACE YOUR BETS"
    d.text((W / 2 - d.textlength(t, font=f) / 2, 70), t, font=f, fill=GOLD)
    # betting circle
    d.ellipse([W / 2 - 95, 360, W / 2 + 95, 550], outline=GOLD, width=4)
    d.ellipse([W / 2 - 85, 370, W / 2 + 85, 540], outline=GOLD_DARK, width=1)
    if amount:
        st = chip_stack(amount)
        img.alpha_composite(st, (int(W / 2 - 45), int(470 - st.size[1] / 2)))
    txt = f"${amount:,}"
    ft = font(28)
    d.text((W / 2 - d.textlength(txt, font=ft) / 2, 560), txt, font=ft, fill=CREAM)
    pill(d, 52, 52, f"WALLET ${wallet:,}", (40, 6, 10))
    for label, val, x in (("PERFECT PAIRS", side_pp, 170), ("21 + 3", side_t3, W - 170)):
        d.ellipse([x - 60, 400, x + 60, 520], outline=(235, 200, 120), width=2)
        fl = font(13)
        d.text((x - d.textlength(label, font=fl) / 2, 445), label, font=fl, fill=(235, 200, 120))
        if val:
            v = f"${val:,}"
            d.text((x - d.textlength(v, font=fl) / 2, 465), v, font=fl, fill=CREAM)
    return to_jpeg(img)


def render_table(game: "BlackjackGame", reveal: bool, dealer_count: int | None = None,
                 hand_counts: list | None = None, show_results: bool = True, banner: str | None = None) -> io.BytesIO:
    """Draw the table. dealer_count / hand_counts show only the first N cards (for the dealing animation)."""
    img = render_felt()
    d = ImageDraw.Draw(img)

    dealer = game.dealer[:dealer_count] if dealer_count is not None else game.dealer
    if dealer:
        shown = dealer if reveal else dealer[:1]
        step = 78
        start = W / 2 - (CARD_W + step * (len(dealer) - 1)) / 2
        for i, c in enumerate(dealer):
            img.alpha_composite(render_card(c, hidden=(i == 1 and not reveal)), (int(start + i * step), 48))
        dtotal, _ = hand_total(shown)
        label = f"DEALER  {dtotal}" + ("" if reveal or len(dealer) < 2 else " + ?")
        pill(d, 52, 52, label, (40, 6, 10))
    pill(d, W - 220, 52, f"SHOE {len(game.shoe.cards)} cards", (40, 6, 10), size=16)

    n = len(game.hands)
    zone_w = (W - 120) / n
    for idx, hand in enumerate(game.hands):
        cards = hand["cards"][:hand_counts[idx]] if hand_counts is not None else hand["cards"]
        cstep = 62 if n == 1 else (46 if n == 2 else 32)
        stack_w = CARD_W + cstep * (max(len(cards), 1) - 1)
        zx = 60 + idx * zone_w + zone_w / 2
        x0 = zx - stack_w / 2
        for i, c in enumerate(cards):
            img.alpha_composite(render_card(c), (int(x0 + i * cstep), int(384 - i * 6)))
        if cards:
            total, soft = hand_total(cards)
            active = idx == game.active and not game.finished
            if show_results and hand.get("result"):
                colors = {"WIN": (20, 120, 50), "BLACKJACK": (180, 130, 20), "LOSE": (60, 60, 64),
                          "BUST": (60, 60, 64), "PUSH": (70, 70, 120), "SURRENDER": (60, 60, 64)}
                pill(d, zx - 70, 548, f"{hand['result']}  {total}", colors.get(hand["result"], (40, 6, 10)))
            else:
                pill(d, zx - 40, 548, f"{'SOFT ' if soft and total < 21 else ''}{total}",
                     (200, 150, 30) if active else (40, 6, 10), fg=(20, 10, 0) if active else (255, 255, 255))
        chips = chip_stack(hand["bet"])
        img.alpha_composite(chips, (int(zx - stack_w / 2 - 100), int(500 - chips.size[1] + 30)))
        bet_txt = f"${hand['bet']:,}"
        fb = font(16)
        d.text((zx - stack_w / 2 - 55 - d.textlength(bet_txt, font=fb) / 2, 540), bet_txt, font=fb, fill=CREAM)
        if not game.finished and idx == game.active and n > 1:
            d.polygon([(zx - 10, 600), (zx + 10, 600), (zx, 588)], fill=GOLD)

    if banner:
        draw_banner(img, banner)
    return to_jpeg(img)


# ---------------------------------------------------------------- side bets

def perfect_pairs(cards) -> tuple[str, int] | None:
    (r1, s1), (r2, s2) = cards[:2]
    if r1 != r2:
        return None
    if s1 == s2:
        return "Perfect Pair", 25
    if (s1 in RED_SUITS) == (s2 in RED_SUITS):
        return "Colored Pair", 12
    return "Mixed Pair", 6


def twenty_one_plus_three(cards, upcard) -> tuple[str, int] | None:
    three = list(cards[:2]) + [upcard]
    ranks = [RANKS.index(r) for r, _ in three]       # A=0 ... K=12
    suits = {s for _, s in three}
    flush = len(suits) == 1
    trips = len({r for r, _ in three}) == 1
    srt = sorted(ranks)
    straight = (srt[2] - srt[0] == 2 and len(set(srt)) == 3) or srt == [0, 11, 12]  # Q-K-A
    if trips and flush:
        return "Suited Trips", 100
    if straight and flush:
        return "Straight Flush", 40
    if trips:
        return "Three of a Kind", 30
    if straight:
        return "Straight", 10
    if flush:
        return "Flush", 5
    return None


# ---------------------------------------------------------------- game state

class BlackjackGame:
    def __init__(self, cog: "Blackjack", player: "discord.abc.User", bet: int, shoe: Shoe,
                 side_pp: int = 0, side_t3: int = 0):
        self.cog = cog
        self.player = player
        self.shoe = shoe
        self.reshuffled = False
        if shoe.needs_shuffle():
            shoe.shuffle()
            self.reshuffled = True
        self.hands = [{"cards": [shoe.draw()], "bet": bet, "done": False, "doubled": False, "result": None}]
        self.dealer = [shoe.draw()]
        self.hands[0]["cards"].append(shoe.draw())
        self.dealer.append(shoe.draw())
        self.active = 0
        self.finished = False
        self.insurance = 0
        self.acted = False         # insurance/surrender only before the first move
        self.status = ""
        self.base_bet = bet
        # side bets are decided on the first two cards and the dealer's up card
        self.side_pp, self.side_t3 = side_pp, side_t3
        self.side_payout = 0
        self.side_lines: list[str] = []
        first_two = self.hands[0]["cards"][:2]
        if side_pp:
            hit = perfect_pairs(first_two)
            if hit:
                self.side_payout += side_pp * (hit[1] + 1)
                self.side_lines.append(f"💎 Perfect Pairs: **{hit[0]}** pays {hit[1]}:1 → **+${side_pp * hit[1]:,}**")
            else:
                self.side_lines.append(f"Perfect Pairs: no pair (-${side_pp:,})")
        if side_t3:
            hit = twenty_one_plus_three(first_two, self.dealer[0])
            if hit:
                self.side_payout += side_t3 * (hit[1] + 1)
                self.side_lines.append(f"🎲 21+3: **{hit[0]}** pays {hit[1]}:1 → **+${side_t3 * hit[1]:,}**")
            else:
                self.side_lines.append(f"21+3: no hand (-${side_t3:,})")
        self.net = 0
        self.main_net = 0
        self.streak = 0
        self.streak_bonus = 0

    @property
    def hand(self):
        return self.hands[self.active]

    def can_double(self) -> bool:
        return len(self.hand["cards"]) == 2 and not self.hand["done"]

    def can_split(self) -> bool:
        c = self.hand["cards"]
        return len(c) == 2 and card_value(c[0][0]) == card_value(c[1][0]) and len(self.hands) < 4

    def can_surrender(self) -> bool:
        return not self.acted and len(self.hands) == 1 and len(self.hand["cards"]) == 2

    def can_insure(self) -> bool:
        return not self.acted and self.dealer[0][0] == "A" and self.insurance == 0

    def advance(self):
        """Move to the next unfinished hand, or finish if none are left."""
        while self.active < len(self.hands) and self.hands[self.active]["done"]:
            self.active += 1
        if self.active >= len(self.hands):
            self.active = len(self.hands) - 1
            return False
        return True

    def hit(self):
        self.acted = True
        self.hand["cards"].append(self.shoe.draw())
        total, _ = hand_total(self.hand["cards"])
        if total >= 21:
            self.hand["done"] = True

    def stand(self):
        self.acted = True
        self.hand["done"] = True

    def double(self):
        self.acted = True
        self.hand["bet"] *= 2
        self.hand["doubled"] = True
        self.hand["cards"].append(self.shoe.draw())
        self.hand["done"] = True

    def split(self):
        self.acted = True
        h = self.hand
        second = {"cards": [h["cards"].pop()], "bet": h["bet"], "done": False, "doubled": False, "result": None}
        h["cards"].append(self.shoe.draw())
        second["cards"].append(self.shoe.draw())
        self.hands.insert(self.active + 1, second)
        if h["cards"][0][0] == "A":            # split aces: one card each, no more
            h["done"] = second["done"] = True
        else:
            for hh in (h, second):
                if hand_total(hh["cards"])[0] == 21:
                    hh["done"] = True

    def play_dealer(self):
        natural = len(self.hands) == 1 and is_blackjack(self.hands[0]["cards"])
        live = [h for h in self.hands if h["result"] is None and hand_total(h["cards"])[0] <= 21]
        if natural:
            return  # a player blackjack is paid without the dealer drawing
        if not live:
            return
        while hand_total(self.dealer)[0] < 17:
            self.dealer.append(self.shoe.draw())

    def settle(self) -> int:
        """Decide every hand. Returns the cash to hand back to the player."""
        self.finished = True
        self.play_dealer()
        dealer_total, _ = hand_total(self.dealer)
        dealer_bj = is_blackjack(self.dealer)
        payout = self.side_payout
        if self.insurance:
            payout += self.insurance * 3 if dealer_bj else 0
        natural_ok = len(self.hands) == 1
        for h in self.hands:
            if h["result"] == "SURRENDER":
                payout += h["bet"] // 2
                continue
            total, _ = hand_total(h["cards"])
            player_bj = natural_ok and is_blackjack(h["cards"])
            if total > 21:
                h["result"] = "BUST"
            elif player_bj and not dealer_bj:
                h["result"] = "BLACKJACK"
                payout += h["bet"] + (h["bet"] * 3) // 2
            elif dealer_bj and not player_bj:
                h["result"] = "LOSE"
            elif player_bj and dealer_bj:
                h["result"] = "PUSH"
                payout += h["bet"]
            elif dealer_total > 21 or total > dealer_total:
                h["result"] = "WIN"
                payout += h["bet"] * 2
            elif total == dealer_total:
                h["result"] = "PUSH"
                payout += h["bet"]
            else:
                h["result"] = "LOSE"
        return payout

    def total_staked(self) -> int:
        return sum(h["bet"] for h in self.hands) + self.insurance + self.side_pp + self.side_t3


# ---------------------------------------------------------------- screen + animation

FRAME_DELAY = 0.65
FELT_RED = discord.Color.from_rgb(150, 12, 28)


class Screen:
    """Puts table frames on one message, whether the hand began from a slash command or a button."""

    def __init__(self, interaction: discord.Interaction, already_shown: bool = False):
        self.interaction = interaction
        self.shown = already_shown

    async def show(self, embed: discord.Embed, buf: io.BytesIO, view: discord.ui.View | None = None):
        file = discord.File(buf, filename="table.jpg")
        embed.set_image(url="attachment://table.jpg")
        i = self.interaction
        if not self.shown and not i.response.is_done():
            self.shown = True
            if i.type == discord.InteractionType.component:
                await i.response.edit_message(embed=embed, attachments=[file], view=view)
            elif view is not None:
                await i.response.send_message(embed=embed, file=file, view=view)
            else:
                await i.response.send_message(embed=embed, file=file)
        else:
            self.shown = True
            await i.edit_original_response(embed=embed, attachments=[file], view=view)


def result_banner(g: "BlackjackGame") -> str:
    results = [h["result"] for h in g.hands]
    if "BLACKJACK" in results:
        return "BLACKJACK!"
    if results == ["SURRENDER"]:
        return "SURRENDERED"
    if g.main_net > 0:
        return "YOU WIN"
    if g.main_net == 0:
        return "PUSH"
    if is_blackjack(g.dealer):
        return "DEALER BLACKJACK"
    if all(r == "BUST" for r in results):
        return "BUST"
    return "DEALER WINS"


# ---------------------------------------------------------------- buttons

class TableView(discord.ui.View):
    def __init__(self, game: "BlackjackGame", interaction: discord.Interaction):
        super().__init__(timeout=TURN_TIMEOUT)
        self.game = game
        self.last_interaction = interaction
        self.refresh_buttons()

    def refresh_buttons(self):
        g = self.game
        cash = g.cog.wallet(g.player.id)
        self.double_btn.disabled = not g.can_double() or cash < g.hand["bet"]
        self.split_btn.disabled = not g.can_split() or cash < g.hand["bet"]
        self.surrender_btn.disabled = not g.can_surrender()
        self.insurance_btn.disabled = cash < g.hands[0]["bet"] // 2
        if not g.can_insure() and self.insurance_btn in self.children:
            self.remove_item(self.insurance_btn)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.game.player.id:
            await interaction.response.send_message("🃏 This isn't your table. Start your own with `/blackjack play`.", ephemeral=True)
            return False
        self.last_interaction = interaction
        return True

    async def dealer_peek(self, interaction: discord.Interaction) -> bool:
        """Dealer showing an Ace checks for blackjack once you pass on insurance."""
        g = self.game
        if not g.acted and g.dealer[0][0] == "A" and is_blackjack(g.dealer):
            g.acted = True
            g.status = "🂡 Dealer peeks… **blackjack.**"
            await self.finish(Screen(interaction))
            return True
        return False

    async def after_move(self, interaction: discord.Interaction):
        g = self.game
        if not g.advance():
            await self.finish(Screen(interaction))
            return
        self.refresh_buttons()
        await Screen(interaction).show(g.cog.embed(g, "turn"), render_table(g, reveal=False), view=self)

    async def finish(self, screen: Screen):
        """Settle, then play out the dealer's cards one at a time and land on the result banner."""
        g = self.game
        self.stop()
        cog = g.cog
        await cog.finish(g)
        for count in range(2, len(g.dealer) + 1):
            await screen.show(cog.embed(g, "dealer"),
                              render_table(g, reveal=True, dealer_count=count, show_results=False), view=None)
            await asyncio.sleep(FRAME_DELAY)
        await screen.show(cog.embed(g, "done"), render_table(g, reveal=True, banner=result_banner(g)),
                          view=PlayAgainView(cog, g.player, g.base_bet, g.side_pp, g.side_t3))

    @discord.ui.button(label="Hit", emoji="🃏", style=discord.ButtonStyle.primary)
    async def hit_btn(self, interaction: discord.Interaction, _):
        if await self.dealer_peek(interaction):
            return
        self.game.hit()
        await self.after_move(interaction)

    @discord.ui.button(label="Stand", emoji="✋", style=discord.ButtonStyle.success)
    async def stand_btn(self, interaction: discord.Interaction, _):
        if await self.dealer_peek(interaction):
            return
        self.game.stand()
        await self.after_move(interaction)

    @discord.ui.button(label="Double", emoji="💰", style=discord.ButtonStyle.secondary)
    async def double_btn(self, interaction: discord.Interaction, _):
        if await self.dealer_peek(interaction):
            return
        g = self.game
        if not g.cog.take(g.player.id, g.hand["bet"]):
            return await interaction.response.send_message("❌ Not enough cash to double.", ephemeral=True)
        g.double()
        await self.after_move(interaction)

    @discord.ui.button(label="Split", emoji="✂️", style=discord.ButtonStyle.secondary)
    async def split_btn(self, interaction: discord.Interaction, _):
        if await self.dealer_peek(interaction):
            return
        g = self.game
        if not g.cog.take(g.player.id, g.hand["bet"]):
            return await interaction.response.send_message("❌ Not enough cash to split.", ephemeral=True)
        g.split()
        await self.after_move(interaction)

    @discord.ui.button(label="Surrender", emoji="🏳️", style=discord.ButtonStyle.danger)
    async def surrender_btn(self, interaction: discord.Interaction, _):
        if await self.dealer_peek(interaction):
            return
        g = self.game
        g.hand["result"] = "SURRENDER"
        g.hand["done"] = True
        g.acted = True
        await self.finish(Screen(interaction))

    @discord.ui.button(label="Insurance", emoji="🛡️", style=discord.ButtonStyle.secondary, row=1)
    async def insurance_btn(self, interaction: discord.Interaction, _):
        g = self.game
        cost = g.hands[0]["bet"] // 2
        if not g.cog.take(g.player.id, cost):
            return await interaction.response.send_message("❌ Not enough cash for insurance.", ephemeral=True)
        g.insurance = cost
        if is_blackjack(g.dealer):
            g.status = "🛡️ Insurance pays! Dealer has blackjack."
            await self.finish(Screen(interaction))
            return
        g.status = f"🛡️ Insurance ${cost:,} placed. Dealer doesn't have blackjack, so it's lost. Play on."
        g.acted = True
        self.refresh_buttons()
        await Screen(interaction).show(g.cog.embed(g, "turn"), render_table(g, reveal=False), view=self)

    async def on_timeout(self):
        g = self.game
        if g.finished:
            return
        for h in g.hands:
            h["done"] = True
        g.status = "⏰ You walked away, so your hands stood."
        try:
            await self.finish(Screen(self.last_interaction, already_shown=True))
        except discord.HTTPException:
            await g.cog.finish(g)   # message is gone; still settle the money


class BetView(discord.ui.View):
    """Stack chips, then deal."""

    def __init__(self, cog: "Blackjack", player, amount: int = 0, side_pp: int = 0, side_t3: int = 0):
        super().__init__(timeout=180)
        self.cog, self.player = cog, player
        self.amount, self.side_pp, self.side_t3 = amount, side_pp, side_t3

    def embed(self) -> discord.Embed:
        e = discord.Embed(title="♠️ LUKE.exe Casino — Blackjack", color=FELT_RED,
                          description="Tap chips to build your bet, then **Deal**.")
        if self.side_pp or self.side_t3:
            e.description += f"\nSide bets: Perfect Pairs ${self.side_pp:,} • 21+3 ${self.side_t3:,}"
        return e

    async def redraw(self, interaction: discord.Interaction):
        buf = render_betting(self.amount, self.cog.wallet(self.player.id), self.side_pp, self.side_t3)
        await Screen(interaction).show(self.embed(), buf, view=self)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.player.id:
            await interaction.response.send_message("Start your own with `/blackjack play`.", ephemeral=True)
            return False
        return True

    async def add(self, interaction: discord.Interaction, value: int):
        wallet = self.cog.wallet(self.player.id)
        if self.amount + value + self.side_pp + self.side_t3 > wallet:
            return await interaction.response.send_message(f"❌ That's more than your **${wallet:,}** wallet.", ephemeral=True)
        if self.amount + value > MAX_BET:
            return await interaction.response.send_message(f"❌ Table max is ${MAX_BET:,}.", ephemeral=True)
        self.amount += value
        await self.redraw(interaction)

    @discord.ui.button(label="$100", style=discord.ButtonStyle.secondary, emoji="⚫")
    async def c100(self, i: discord.Interaction, _):
        await self.add(i, 100)

    @discord.ui.button(label="$500", style=discord.ButtonStyle.secondary, emoji="🟣")
    async def c500(self, i: discord.Interaction, _):
        await self.add(i, 500)

    @discord.ui.button(label="$1K", style=discord.ButtonStyle.secondary, emoji="🟡")
    async def c1k(self, i: discord.Interaction, _):
        await self.add(i, 1_000)

    @discord.ui.button(label="$5K", style=discord.ButtonStyle.secondary, emoji="🟠")
    async def c5k(self, i: discord.Interaction, _):
        await self.add(i, 5_000)

    @discord.ui.button(label="Clear", style=discord.ButtonStyle.danger, row=1)
    async def clear(self, i: discord.Interaction, _):
        self.amount = 0
        await self.redraw(i)

    @discord.ui.button(label="Deal", emoji="🃏", style=discord.ButtonStyle.success, row=1)
    async def deal(self, i: discord.Interaction, _):
        if self.amount < MIN_BET:
            return await i.response.send_message("❌ Put some chips down first.", ephemeral=True)
        self.stop()
        await self.cog.start_hand(i, self.amount, self.side_pp, self.side_t3)


class PlayAgainView(discord.ui.View):
    def __init__(self, cog: "Blackjack", player, bet: int, side_pp: int = 0, side_t3: int = 0):
        super().__init__(timeout=120)
        self.cog, self.player, self.bet = cog, player, bet
        self.side_pp, self.side_t3 = side_pp, side_t3
        self.again.label = f"Deal again (${bet:,})"

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.player.id:
            await interaction.response.send_message("Start your own with `/blackjack play`.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Deal again", emoji="🔁", style=discord.ButtonStyle.success)
    async def again(self, interaction: discord.Interaction, _):
        self.stop()
        await self.cog.start_hand(interaction, self.bet, self.side_pp, self.side_t3)

    @discord.ui.button(label="Change bet", emoji="🪙", style=discord.ButtonStyle.secondary)
    async def change(self, interaction: discord.Interaction, _):
        self.stop()
        await BetView(self.cog, self.player, 0, self.side_pp, self.side_t3).redraw(interaction)


# ---------------------------------------------------------------- cog

class Blackjack(commands.Cog):
    blackjack_group = app_commands.Group(name="blackjack", description="🃏 Casino blackjack", guild_only=True)

    def __init__(self, bot):
        self.bot = bot
        self.shoes: dict[int, Shoe] = {}       # one shared shoe per server
        self.playing: set[int] = set()         # one table per person at a time

    # ----- wallet (same file as the rest of the economy)

    def load_data(self):
        if os.path.exists(ECON_FILE):
            try:
                with open(ECON_FILE, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return {}
        return {}

    def save_data(self, data):
        tmp = ECON_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f, indent=4)
        os.replace(tmp, ECON_FILE)

    def _user(self, data, user_id):
        u = data.setdefault(str(user_id), {})
        for k, v in {"cash": 500, "bank": 0, "bj_wins": 0, "bj_losses": 0, "bj_pushes": 0,
                     "bj_profit": 0, "bj_streak": 0, "bj_max_streak": 0, "bj_blackjacks": 0,
                     "inventory": []}.items():
            u.setdefault(k, v)
        return u

    def get_user_data(self, user_id):
        data = self.load_data()
        return self._user(data, user_id)

    def wallet(self, user_id) -> int:
        return self.get_user_data(user_id)["cash"]

    def take(self, user_id, amount: int) -> bool:
        data = self.load_data()
        u = self._user(data, user_id)
        if u["cash"] < amount:
            return False
        u["cash"] -= amount
        self.save_data(data)
        return True

    # ----- game flow

    def embed(self, g: BlackjackGame, phase: str) -> discord.Embed:
        """phase: dealing | turn | dealer | done"""
        lines = []
        if g.status:
            lines.append(g.status)
        if phase == "dealing":
            lines.append("🃏 Dealing…")
        elif phase == "turn":
            lines.append(f"Playing hand **{g.active + 1}** of {len(g.hands)}." if len(g.hands) > 1 else "Your move.")
            if g.can_insure():
                lines.append("Dealer shows an **Ace**. Want insurance?")
        elif phase == "dealer":
            lines.append("🂠 Dealer plays…")
        else:
            if g.net > 0:
                lines.append(f"💰 You won **${g.net:,}**")
            elif g.net < 0:
                lines.append(f"💀 You lost **${-g.net:,}**")
            else:
                lines.append("🤝 Push. Your bet is back.")
            if g.streak_bonus:
                lines.append(f"🔥 {g.streak}-win streak bonus: **+${g.streak_bonus:,}**")
        if g.side_lines and phase in ("turn", "done"):
            lines.extend(g.side_lines)
        if g.reshuffled and phase in ("dealing", "turn"):
            lines.append("🔀 *Fresh shoe shuffled.*")
        color = FELT_RED
        if phase == "done":
            color = discord.Color.gold() if g.net > 0 else (discord.Color.dark_red() if g.net < 0 else discord.Color.light_grey())
        e = discord.Embed(title="♠️ LUKE.exe Casino — Blackjack", description="\n".join(lines), color=color)
        e.set_footer(text=f"{g.player.display_name} • Wallet ${self.wallet(g.player.id):,} • On the table ${g.total_staked():,}",
                     icon_url=g.player.display_avatar.url)
        return e

    async def start_hand(self, interaction: discord.Interaction, bet: int, side_pp: int = 0, side_t3: int = 0):
        uid = interaction.user.id

        async def say(msg):
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)

        if uid in self.playing:
            return await say("🃏 You're already at a table. Finish that hand first.")
        if not MIN_BET <= bet <= MAX_BET:
            return await say(f"❌ Bets are ${MIN_BET:,} to ${MAX_BET:,}.")
        if side_pp > bet or side_t3 > bet:
            return await say("❌ Side bets can't be bigger than your main bet.")
        if not self.take(uid, bet + side_pp + side_t3):
            return await say(f"❌ You only have **${self.wallet(uid):,}** cash.")

        self.playing.add(uid)
        try:
            shoe = self.shoes.setdefault(interaction.guild_id or 0, Shoe())
            g = BlackjackGame(self, interaction.user, bet, shoe, side_pp, side_t3)
            screen = Screen(interaction)

            # dealt like a real table: you, dealer, you, dealer face down
            for p_count, d_count in ((1, 1), (2, 1)):
                await screen.show(self.embed(g, "dealing"),
                                  render_table(g, reveal=False, dealer_count=d_count, hand_counts=[p_count]), view=None)
                await asyncio.sleep(FRAME_DELAY)

            view = TableView(g, interaction)
            dealer_bj = is_blackjack(g.dealer)
            player_bj = is_blackjack(g.hands[0]["cards"])
            if player_bj or (dealer_bj and g.dealer[0][0] != "A"):
                # naturals end the hand right away (dealer peeks under a ten)
                g.hands[0]["done"] = True
                await view.finish(screen)
                return
            await screen.show(self.embed(g, "turn"), render_table(g, reveal=False), view=view)
        except Exception:
            # if Discord hiccups mid-deal, settle so the bet isn't stuck and the player can sit again
            if "g" in locals() and not g.finished:
                for h in g.hands:
                    h["done"] = True
                await self.finish(g)
            self.playing.discard(uid)
            raise

    async def finish(self, g: BlackjackGame):
        """Settle the hand, pay out, record stats."""
        if g.finished:
            return
        staked = g.total_staked()
        payout = g.settle()
        g.net = payout - staked
        # the record and streak follow the main hand; side bets and insurance only change the money
        insurance_back = g.insurance * 3 if g.insurance and is_blackjack(g.dealer) else 0
        main_staked = sum(h["bet"] for h in g.hands)
        g.main_net = (payout - g.side_payout - insurance_back) - main_staked

        data = self.load_data()
        u = self._user(data, g.player.id)
        results = [h["result"] for h in g.hands]
        g.streak_bonus = 0
        if g.main_net > 0:
            u["bj_wins"] += 1
            u["bj_streak"] += 1
            u["bj_max_streak"] = max(u["bj_max_streak"], u["bj_streak"])
            if u["bj_streak"] >= 5:
                g.streak_bonus = int(g.main_net * 0.25)
            elif u["bj_streak"] >= 3:
                g.streak_bonus = int(g.main_net * 0.10)
        elif g.main_net < 0:
            u["bj_losses"] += 1
            u["bj_streak"] = 0
        else:
            u["bj_pushes"] += 1
        if "BLACKJACK" in results:
            u["bj_blackjacks"] += 1
        g.streak = u["bj_streak"]
        u["cash"] += payout + g.streak_bonus
        u["bj_profit"] += g.net + g.streak_bonus
        self.save_data(data)
        self.playing.discard(g.player.id)

    # ----- commands

    @blackjack_group.command(name="play", description="🃏 Sit down at the red felt table")
    @app_commands.describe(
        bet=f"Main bet (${MIN_BET:,} – ${MAX_BET:,}). Leave empty to bet with chips.",
        perfect_pairs="Side bet: your first two cards are a pair (pays up to 25:1)",
        twenty_one_plus_three="Side bet: your 2 cards + dealer's up card make a poker hand (up to 100:1)",
    )
    async def play(self, interaction: discord.Interaction,
                   bet: Optional[app_commands.Range[int, MIN_BET, MAX_BET]] = None,
                   perfect_pairs: app_commands.Range[int, 0, MAX_BET] = 0,
                   twenty_one_plus_three: app_commands.Range[int, 0, MAX_BET] = 0):
        if bet is None:
            await BetView(self, interaction.user, 0, perfect_pairs, twenty_one_plus_three).redraw(interaction)
            return
        await self.start_hand(interaction, bet, perfect_pairs, twenty_one_plus_three)

    @blackjack_group.command(name="leaderboard", description="🏆 Biggest blackjack winners in this server")
    async def leaderboard(self, interaction: discord.Interaction):
        data = self.load_data()
        rows = []
        for uid, u in data.items():
            if not uid.isdigit() or not isinstance(u, dict):
                continue
            games = u.get("bj_wins", 0) + u.get("bj_losses", 0) + u.get("bj_pushes", 0)
            member = interaction.guild.get_member(int(uid)) if interaction.guild else None
            if games and member:
                rows.append((u.get("bj_profit", 0), member, u))
        if not rows:
            return await interaction.response.send_message("Nobody has played yet. Be the first: `/blackjack play`", ephemeral=True)
        rows.sort(key=lambda r: r[0], reverse=True)
        medals = ["🥇", "🥈", "🥉"]
        lines = []
        for i, (profit, member, u) in enumerate(rows[:10]):
            tag = medals[i] if i < 3 else f"`#{i + 1}`"
            lines.append(f"{tag} **{member.display_name}** — **${profit:+,}** • {u.get('bj_wins', 0)}W/{u.get('bj_losses', 0)}L"
                         f" • 🂡 {u.get('bj_blackjacks', 0)} • best streak {u.get('bj_max_streak', 0)}")
        me = next((i for i, r in enumerate(rows) if r[1].id == interaction.user.id), None)
        e = discord.Embed(title="🏆 Blackjack Leaderboard", description="\n".join(lines), color=FELT_RED)
        if me is not None and me >= 10:
            e.set_footer(text=f"You're #{me + 1} with ${rows[me][0]:+,}")
        await interaction.response.send_message(embed=e)

    @blackjack_group.command(name="stats", description="📊 Your blackjack record")
    async def stats(self, interaction: discord.Interaction, member: discord.Member | None = None):
        who = member or interaction.user
        u = self.get_user_data(who.id)
        total = u["bj_wins"] + u["bj_losses"] + u["bj_pushes"]
        rate = u["bj_wins"] / total * 100 if total else 0
        embed = discord.Embed(title=f"♠️ {who.display_name}'s Blackjack Record", color=discord.Color.from_rgb(150, 12, 28))
        embed.add_field(name="Record", value=f"**{u['bj_wins']}**W • **{u['bj_losses']}**L • **{u['bj_pushes']}**P")
        embed.add_field(name="Win rate", value=f"**{rate:.1f}%** of {total}")
        embed.add_field(name="Net profit", value=f"**${u['bj_profit']:+,}**")
        embed.add_field(name="Blackjacks", value=f"🂡 **{u['bj_blackjacks']}**")
        embed.add_field(name="Streak", value=f"🔥 **{u['bj_streak']}** (best {u['bj_max_streak']})")
        embed.set_thumbnail(url=who.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    @blackjack_group.command(name="rules", description="📖 How the table plays")
    async def rules(self, interaction: discord.Interaction):
        embed = discord.Embed(title="📖 House Rules", color=discord.Color.from_rgb(150, 12, 28), description=(
            f"• {DECKS}-deck shoe, shared by everyone in the server, reshuffled when it runs low\n"
            "• **Blackjack pays 3:2**, insurance pays 2:1\n"
            "• Dealer **stands on all 17s** and checks for blackjack first\n"
            "• **Double** on any first two cards (one more card)\n"
            "• **Split** matching cards up to 4 hands; split aces get one card each\n"
            "• **Surrender** your first two cards to get half your bet back\n"
            "• Win 3 in a row for a +10% bonus, 5 in a row for +25%\n"
            "• **Perfect Pairs** side bet: mixed 6:1, colored 12:1, perfect 25:1\n"
            "• **21+3** side bet: flush 5:1, straight 10:1, trips 30:1, straight flush 40:1, suited trips 100:1\n"
            f"• Walk away for {TURN_TIMEOUT // 60} minutes and your hand stands"))
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Blackjack(bot))
