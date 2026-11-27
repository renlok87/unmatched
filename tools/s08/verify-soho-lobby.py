"""Run a two-account Soho lobby and one complete turn on the dedicated local test backend."""
import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen


API = "http://127.0.0.1:3019/graphql"
SOHO = "cc92745cc858c94223a24c9be"
DEFAULT = "c121b47f8d6eb28daccb76d05"
ROOM = "id code status boardId players {userId isReady}"
STATE = "sequenceNumber currentTurnPlayerId turnCount phase state"


class GraphQLError(RuntimeError):
    pass


def gql(query, variables=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(API, data=json.dumps({"query": query, "variables": variables or {}}).encode(), headers=headers)
    with urlopen(request, timeout=10) as response:
        result = json.load(response)
    if result.get("errors"):
        raise GraphQLError(result["errors"][0]["message"])
    return next(iter(result["data"].values()))


def login(name):
    return gql("mutation($in: LoginDto!) { login(input:$in) {accessToken user {id}} }",
               {"in": {"email": f"{name}@unmatched.com", "password": "password123"}})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reverse", action="store_true", help="give Medusa the first seat and King Arthur the second")
    parser.add_argument("--accounts", nargs=2, choices=("pro", "newbie", "test2", "veteran"),
                        default=("pro", "newbie"), help="two distinct local seed accounts")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.accounts[0] == args.accounts[1]:
        parser.error("--accounts requires two distinct local seed accounts")
    users = [login(name) for name in args.accounts]
    tokens = [u["accessToken"] for u in users]
    ids = [u["user"]["id"] for u in users]
    catalogue = gql("query { heroList(limit:100) { items { id name } } }", token=tokens[0])
    heroes = {h["name"]: h["id"] for h in catalogue["items"]}
    roster = ["Medusa", "King Arthur"] if args.reverse else ["King Arthur", "Medusa"]
    operations = []

    def create(token, board=None):
        options = {"mode": "ONE_V_ONE"}
        if board:
            options["boardId"] = board
        return gql(f"mutation($in: CreateGameDto!) {{ createGame(input:$in) {{{ROOM}}} }}", {"in": options}, token)

    direct = create(tokens[0], SOHO)
    assert direct["boardId"] == SOHO
    operations.append({"createDirect": direct["boardId"]})
    gql("mutation($g:String!) { leaveGame(gameId:$g) }", {"g": direct["id"]}, tokens[0])
    room = create(tokens[0])
    assert room["boardId"] == DEFAULT
    game = room["id"]
    gql(f"mutation($in:JoinGameDto!) {{ joinGame(input:$in) {{{ROOM}}} }}", {"in": {"gameId": game}}, tokens[1])
    choose = f"mutation($g:String!,$b:String!) {{ selectBoard(gameId:$g,boardId:$b) {{{ROOM}}} }}"
    params = {"g": game, "b": SOHO}
    try:
        gql(choose, params, tokens[1])
    except GraphQLError as error:
        assert "хост" in str(error).lower(), str(error)
        operations.append({"guestChooseDenied": str(error)})
    else:
        raise AssertionError("Guest selected the board")
    selected = gql(choose, params, tokens[0])
    assert selected["boardId"] == SOHO
    operations.append({"hostChoose": SOHO})
    for token, hero, player in zip(tokens, roster, ids):
        gql(f"mutation($g:String!,$h:String!) {{ selectHero(gameId:$g,heroId:$h) {{{ROOM}}} }}",
            {"g": game, "h": heroes[hero]}, token)
        ready = gql(f"mutation($g:String!) {{ toggleReady(gameId:$g) {{{ROOM}}} }}", {"g": game}, token)
        assert any(p["userId"] == player and p["isReady"] for p in ready["players"])
    started = gql(f"mutation($g:String!) {{ startGame(gameId:$g) {{{ROOM}}} }}", {"g": game}, tokens[0])
    assert started["boardId"] == SOHO and started["status"] == "IN_PROGRESS"
    operations.append({"started": game, "roster": roster})

    def snapshot(token):
        data = gql(f"query($g:String!) {{ gameState(gameId:$g) {{{STATE}}} }}", {"g": game}, token)
        return data, json.loads(data["state"])

    initial, state = snapshot(tokens[0])
    second_initial, second_state = snapshot(tokens[1])
    assert initial["sequenceNumber"] == second_initial["sequenceNumber"]
    assert state["boardState"] == second_state["boardState"]
    active = ids.index(initial["currentTurnPlayerId"])
    fighter = next(f for f in state["fighters"] if f["ownerId"] == ids[active] and f["type"] == "HERO")
    living = [f for f in state["fighters"] if f["health"] > 0 and f["id"] != fighter["id"]]
    occupied = [f["position"] for f in living]
    enemies = [f["position"] for f in living if f["ownerId"] != ids[active]]
    cells = state["boardState"]["cells"]

    def neighbours(pos):
        return cells[pos["y"]][pos["x"]]["links"]

    def next_move(pos, previous):
        direct = [[q] for q in neighbours(pos) if q not in occupied and q != previous]
        via_ally = [[q, r] for q in neighbours(pos) if q in occupied and q not in enemies
                    for r in neighbours(q) if r not in occupied and r not in (pos, previous)]
        return min(direct or via_ally, key=lambda steps: (abs(steps[-1]["y"] - 2), abs(4 - steps[-1]["x"])))

    position = fighter["position"]
    previous = None
    seq = initial["sequenceNumber"]
    for _ in range(2):
        steps = next_move(position, previous)
        begun = gql(f"mutation($in:BeginManeuverDto!) {{ beginManeuver(input:$in) {{{STATE}}} }}",
                    {"in": {"gameId": game, "expectedSequenceNumber": seq}}, tokens[active])
        pending = json.loads(begun["state"])["metadata"]["pendingManeuver"]["id"]
        moved = gql(f"mutation($in:ManeuverDto!) {{ maneuver(input:$in) {{{STATE}}} }}",
                    {"in": {"gameId": game, "maneuverId": pending,
                            "moves": [{"fighterId": fighter["id"], "path": steps}]}}, tokens[active])
        seq = moved["sequenceNumber"]
        moved_fighter = next(f for f in json.loads(moved["state"])["fighters"] if f["id"] == fighter["id"])
        assert moved_fighter["position"] == steps[-1]
        operations.append({"maneuver": steps, "sequence": seq, "cost": len(steps)})
        previous, position = position, steps[-1]
    if moved["currentTurnPlayerId"] == ids[active]:
        ended = gql(f"mutation($in:EndTurnDto!) {{ endTurn(input:$in) {{{STATE}}} }}",
                    {"in": {"gameId": game}}, tokens[active])
        assert ended["currentTurnPlayerId"] == ids[1 - active]

    for index, token in enumerate(tokens, start=1):
        result, after = snapshot(token)
        assert result["currentTurnPlayerId"] == ids[1 - active]
        assert after["boardState"] == state["boardState"]
        assert next(f for f in after["fighters"] if f["id"] == fighter["id"])["position"] == position
        (args.out / f"match-p{index}.json").write_text(json.dumps(after["boardState"], indent=2) + "\n", encoding="utf-8", newline="\n")
        operations.append({"viewer": index, "sequence": result["sequenceNumber"], "activeSeat": 2 - active,
                           "turn": result["turnCount"]})
    (args.out / "lobby-turn.json").write_text(json.dumps({"gameId": game, "boardId": SOHO, "api": API,
                                                         "operations": operations}, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{game}: both authenticated match views received seat {2 - active} after two maneuvers")


if __name__ == "__main__":
    main()
