import discord
from discord.ext import commands
from threading import Thread
from flask import Flask
import os
import json
from datetime import datetime, timedelta

# -----------------------
# Render 무료 플랜 유지를 위한 Flask 웹 서버
# -----------------------
app = Flask('')

@app.route('/')
def home():
    return "Bot is alive!"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()


intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

POINTS_FILE = "points.json"
BETTING_FILE = "betting.json"


# -----------------------
# 데이터 처리
# -----------------------
def load_json(file, default):
    if os.path.exists(file):
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


points = load_json(POINTS_FILE, {})

betting = load_json(BETTING_FILE, {
    "active": False,
    "betting_open": True,
    "team_a": "",
    "team_b": "",
    "bets": {}
})


# -----------------------
# 유저 포인트
# -----------------------
def get_points(uid):
    uid = str(uid)

    if uid not in points:
        points[uid] = {
            "points": 0,
            "last_attendance": ""
        }
        save_json(POINTS_FILE, points)

    return points[uid]


# -----------------------
# 봇 시작
# -----------------------
@bot.event
async def on_ready():
    print(f"{bot.user} 로그인 완료")


# -----------------------
# 출석
# -----------------------
@bot.command()
async def 출석(ctx):
    user = get_points(ctx.author.id)
    now = datetime.now()

    if user["last_attendance"]:
        last = datetime.fromisoformat(user["last_attendance"])
        remain = timedelta(hours=24) - (now - last)

        if remain.total_seconds() > 0:
            h = int(remain.total_seconds() // 3600)
            m = int((remain.total_seconds() % 3600) // 60)
            return await ctx.send(f"⏰ {h}시간 {m}분 남음")

    user["points"] += 1000
    user["last_attendance"] = now.isoformat()
    save_json(POINTS_FILE, points)

    await ctx.send(f"출석 완료 +1000 | 현재 {user['points']}")


# -----------------------
# 잔액
# -----------------------
@bot.command()
async def 잔액(ctx):
    user = get_points(ctx.author.id)
    await ctx.send(f"{ctx.author.display_name} : {user['points']:,}")


# -----------------------
# 랭킹
# -----------------------
@bot.command()
async def 랭킹(ctx):
    ranking = sorted(points.items(), key=lambda x: x[1]["points"], reverse=True)

    msg = "🏆 TOP 10\n\n"

    for i, (uid, data) in enumerate(ranking[:10], 1):
        try:
            user = await bot.fetch_user(int(uid))
            name = user.name
        except:
            name = "알수없음"

        msg += f"{i}위 {name} - {data['points']:,}\n"

    await ctx.send(msg)


# -----------------------
# 송금
# -----------------------
@bot.command()
async def 송금(ctx, member: discord.Member, amount: int):

    sender = get_points(ctx.author.id)
    receiver = get_points(member.id)

    if amount <= 0:
        return await ctx.send("0 불가")

    if sender["points"] < amount:
        return await ctx.send("포인트 부족")

    sender["points"] -= amount
    receiver["points"] += amount

    save_json(POINTS_FILE, points)

    await ctx.send(f"{member.mention}에게 {amount:,} 송금")


# -----------------------
# 관리자 지급 / 회수
# -----------------------
@bot.command()
@commands.has_permissions(administrator=True)
async def 지급(ctx, member: discord.Member, amount: int):

    if amount <= 0:
        return await ctx.send("0 불가")

    user = get_points(member.id)
    user["points"] += amount

    save_json(POINTS_FILE, points)

    await ctx.send(f"{member.mention} +{amount:,}")


@bot.command()
@commands.has_permissions(administrator=True)
async def 포인트회수(ctx, member: discord.Member, amount: int):

    if amount <= 0:
        return await ctx.send("0 불가")

    user = get_points(member.id)
    user["points"] -= amount

    if user["points"] < 0:
        user["points"] = 0

    save_json(POINTS_FILE, points)

    await ctx.send(f"{member.mention} -{amount:,}")


# -----------------------
# 내전 생성
# -----------------------
@bot.command()
@commands.has_permissions(administrator=True)
async def 내전생성(ctx, a, b):

    betting["active"] = True
    betting["betting_open"] = True
    betting["team_a"] = a
    betting["team_b"] = b
    betting["bets"] = {}

    save_json(BETTING_FILE, betting)

    await ctx.send(f"A:{a} vs B:{b} 시작!")


# -----------------------
# 베팅
# -----------------------
@bot.command()
async def 베팅(ctx, team, amount: int):

    if not betting["active"]:
        return await ctx.send("내전 없음")

    if not betting["betting_open"]:
        return await ctx.send("베팅 종료")

    if team.upper() not in ["A", "B"]:
        return await ctx.send("A/B만 가능")

    user = get_points(ctx.author.id)

    if user["points"] < amount:
        return await ctx.send("포인트 부족")

    user["points"] -= amount

    uid = str(ctx.author.id)

    if uid not in betting["bets"]:
        betting["bets"][uid] = []

    betting["bets"][uid].append({
        "team": team.upper(),
        "amount": amount
    })

    save_json(POINTS_FILE, points)
    save_json(BETTING_FILE, betting)

    await ctx.send("베팅 완료")


# -----------------------
# 배당
# -----------------------
@bot.command()
async def 배당(ctx):

    a = 0
    b = 0

    for bets in betting["bets"].values():
        for bet in bets:
            if bet["team"] == "A":
                a += bet["amount"]
            else:
                b += bet["amount"]

    await ctx.send(f"A:{a:,} / B:{b:,}")


# -----------------------
# 도박금액
# -----------------------
@bot.command()
async def 도박금액(ctx):

    total = 0

    for bets in betting["bets"].values():
        for bet in bets:
            total += bet["amount"]

    await ctx.send(f"총 베팅: {total:,}")


# -----------------------
# 베팅현황
# -----------------------
@bot.command()
async def 베팅현황(ctx):

    msg = "📊 베팅현황\n\n"

    for uid, bets in betting["bets"].items():
        try:
            user = await bot.fetch_user(int(uid))
            name = user.name
        except:
            name = "알수없음"

        for b in bets:
            msg += f"{name} | {b['team']} | {b['amount']:,}\n"

    await ctx.send(msg)


# -----------------------
# 베팅 종료
# -----------------------
@bot.command()
@commands.has_permissions(administrator=True)
async def 베팅종료(ctx):

    betting["betting_open"] = False
    save_json(BETTING_FILE, betting)

    await ctx.send("베팅 종료")


# -----------------------
# 베팅 취소 (환불)
# -----------------------
@bot.command()
@commands.has_permissions(administrator=True)
async def 베팅취소(ctx):

    for uid, bets in betting["bets"].items():
        user = get_points(uid)

        for b in bets:
            user["points"] += b["amount"]

    betting["active"] = False
    betting["bets"] = {}

    save_json(POINTS_FILE, points)
    save_json(BETTING_FILE, betting)

    await ctx.send("전부 환불 완료")


# -----------------------
# 결과
# -----------------------
@bot.command()
@commands.has_permissions(administrator=True)
async def 결과(ctx, team):

    team = team.upper()

    total = 0
    win = 0

    for bets in betting["bets"].values():
        for b in bets:
            total += b["amount"]
            if b["team"] == team:
                win += b["amount"]

    if win == 0:
        return await ctx.send("승리 베팅 없음")

    for uid, bets in betting["bets"].items():
        for b in bets:
            if b["team"] == team:
                reward = int(total * (b["amount"] / win))
                user = get_points(uid)
                user["points"] += reward

    betting["active"] = False
    betting["bets"] = {}

    save_json(POINTS_FILE, points)
    save_json(BETTING_FILE, betting)

    await ctx.send(f"{team} 승리!")


# -----------------------
# 도움말
# -----------------------
@bot.command()
async def 도움말(ctx):
    await ctx.send("""
!출석 !잔액 !랭킹
!송금
!베팅 A/B 금액
!배당
!도박금액
!베팅현황
!내전생성
!결과
!베팅종료
!베팅취소
!지급 !포인트회수
""")


# -----------------------
# 실행부 (정리 완료)
# -----------------------
keep_alive() # 가짜 웹 서버 가동

# Render의 Environment Variables 환경 변수에서 'BOT_TOKEN'을 가져와 실행합니다.
RENDER_TOKEN = os.environ.get('BOT_TOKEN')
bot.run(RENDER_TOKEN)