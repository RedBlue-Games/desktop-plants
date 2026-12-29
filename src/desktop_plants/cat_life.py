"""What the cat does. Each activity is a small script that yields poses and how long to hold them.

Nothing here can go wrong for the player: the cat needs no care and never harms a plant.
"""

import math
import random
from collections.abc import Iterator
from itertools import chain

from PySide6.QtCore import QObject, QPoint, Qt, QTimer
from PySide6.QtGui import QCursor, QImage, QPainter, QPixmap

from desktop_plants import cat_art, tools
from desktop_plants.cat_art import Pose
from desktop_plants.furniture import KINDS
from desktop_plants.plant_art import Frame

CAT = "cat"  # its key among the things that stand somewhere
HALF = 26  # art pixels it needs on each side to sit down
STRIDE = 3.6  # art pixels per walking frame, so that paws don't slide
WALK_MS, JUMP_MS = 75, 36
HIGHEST_JUMP, LONGEST_JUMP = 235, 230  # about 1.2 m, well within a real cat's reach
BODY = Frame(cat_art.WIDTH, cat_art.HEIGHT, cat_art.FOOT[1] - 60, 0, 60)

Script = Iterator[tuple[Pose, int]]


class CatLife(QObject):
    def __init__(self, desktop, item):
        super().__init__(desktop)
        self.desktop, self.item = desktop, item
        self.rng = random.Random()
        self.facing, self.sink = 1, 0
        self.pose = Pose("sit")
        self.hearts: tools.Effect | None = None
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.step)
        item.on_press = self._pressed
        item.on_click = self.pet
        item.on_drop = self._dropped
        self.sink = self._sink_here()
        self.script: Script = self._live()

    @property
    def size(self) -> int:
        return self.desktop.settings.size

    @property
    def here(self) -> QPoint:
        return self.item.foot_position()

    @property
    def perch(self) -> str | None:
        """The furniture it is on, or None on the floor."""
        return self.desktop.data.resting.get(CAT)

    def start(self) -> None:
        self.step()

    def stop(self) -> None:
        self.timer.stop()

    def step(self) -> None:
        pose, wait = next(self.script)
        self.show_pose(pose)
        self.timer.start(wait)

    def play(self, script: Script) -> None:
        """Drop everything for this, then carry on as usual."""
        self.script = chain(script, self._live())
        self.step()

    def show_pose(self, pose: Pose) -> None:
        self.pose = pose
        image = cat_art.draw(self.desktop.data.cat.look, pose)
        if self.facing < 0:
            image = image.flipped(Qt.Orientation.Horizontal)
        if self.sink:  # the front of a bed or box hides its lower part
            sunk = QImage(image.size(), QImage.Format.Format_ARGB32)
            sunk.fill(0)
            painter = QPainter(sunk)
            seen = cat_art.FOOT[1] - self.sink
            painter.drawImage(0, 0, image, 0, 0, image.width(), seen)
            painter.end()
            image = sunk
        self.item.set_sprite(QPixmap.fromImage(image.scaled(image.size() * self.size)))

    # The player

    def _pressed(self, spot: QPoint) -> bool:
        self.stop()  # hold still while being touched or carried
        return False

    def pet(self) -> None:
        self.play(self._petted())

    def _petted(self) -> Script:
        self.desktop.sound("purr")
        if self.hearts is None:

            def done() -> None:
                self.hearts = None

            spot = QPoint(cat_art.FOOT[0] + 5 * self.facing, 30 if self.pose.name == "sit" else 58)
            self.hearts = tools.Effect(
                "hearts", self.size, BODY, self.item.pos(), spot, lambda: None, done
            )
            self.hearts.show()
        name = self.pose.name if self.pose.name in ("loaf", "sleep", "sit") else "sit"
        for frame in range(6):
            yield Pose(name, frame % 2 if name == "sleep" else frame, "happy"), 420

    def _dropped(self) -> None:
        close = [
            ((spot - self.here).manhattanLength(), key, spot, sink)
            for key, spot, sink in self._perches()
        ]
        near = min(close, key=lambda c: c[0], default=None)
        self.sink = 0
        self.desktop.data.resting.pop(CAT, None)
        if near and near[0] < 45 * self.size:
            self._land(near[1], near[2], near[3])
            self.play(self._sit(3))
        else:
            floor = QPoint(self.here.x(), self._floor())
            self.play(self._leap(None, floor, 0))
        self.desktop.save()

    def call(self, spot: QPoint) -> None:
        """Come over to a place on the floor."""
        self.play(chain(self._get_down(), self._walk_to(spot.x()), self._sit(6)))

    # Places

    def _area(self):
        return self.desktop.floor_area()

    def _floor(self) -> int:
        return self._area().bottom() - 5 * self.size

    def _sink_here(self) -> int:
        for key, spot, sink in self._perches():
            if key == self.perch and (spot - self.here).manhattanLength() < 4 * self.size:
                return sink
        return 0

    def _perches(self) -> list[tuple[str, QPoint, int]]:
        """Every (furniture id, spot, how far it sinks in) where the cat could settle."""
        found, size = [], self.size
        for piece in self.desktop.data.furniture:
            corner = self.desktop.furniture_items[piece.id].pos()
            for perch in KINDS[piece.kind].perches:
                spot = corner + QPoint(perch.x, perch.y) * size
                found.append((piece.id, spot, perch.sink))
        for key, left, right, y in self.desktop._surfaces():
            free = [
                x
                for x in range(left + HALF * size, right - HALF * size + 1, 6 * size)
                if self.desktop._is_free(self.item, x, y)
            ]
            if free:
                found.append((key, QPoint(self.rng.choice(free), y), 0))
        area = self._area()
        return [f for f in found if area.contains(f[1].x(), area.center().y())]

    # Moving

    def _face(self, x: float) -> None:
        self.facing = 1 if x >= self.here.x() else -1

    def _walk_to(self, x: int) -> Script:
        area = self._area()
        x = max(area.left() + 50 * self.size, min(area.right() - 50 * self.size, x))
        self._face(x)
        frame, step = 0, STRIDE * self.size
        while abs(x - self.here.x()) > step:
            self.item.stand_at(QPoint(round(self.here.x() + self.facing * step), self._floor()))
            frame = (frame + 1) % 8
            yield Pose("walk", frame), WALK_MS

    def _land(self, key: str | None, spot: QPoint, sink: int) -> None:
        self.item.stand_at(spot)
        self.sink = sink
        if key:
            self.desktop.data.resting[CAT] = key
        self.desktop._stack()

    def _leap(self, key: str | None, end: QPoint, sink: int) -> Script:
        """An arc from here to there, after a crouch to take aim."""
        start = self.here
        self._face(end.x() if end.x() != start.x() else start.x() + self.facing)
        yield Pose("play", 0, "wide"), 260
        self.sink = 0
        self.desktop.data.resting.pop(CAT, None)
        self.desktop._stack()
        height = max(18 * self.size, (start.y() - end.y()) * 0.25 + 22 * self.size)
        distance = math.hypot(end.x() - start.x(), end.y() - start.y()) / self.size
        frames = 7 + round(distance / 26)
        for i in range(1, frames + 1):
            t = i / frames
            y = start.y() + (end.y() - start.y()) * t - height * math.sin(math.pi * t)
            self.item.stand_at(QPoint(round(start.x() + (end.x() - start.x()) * t), round(y)))
            yield Pose("jump", 0, "wide"), JUMP_MS
        # The furniture may have been moved or put away during the jump
        still = [p for p in self._perches() if p[0] == key]
        if key and not still:
            self._land(None, QPoint(end.x(), self._floor()), 0)
        else:
            self._land(key, end, sink)
        yield Pose("play", 0), 160

    def _get_down(self) -> Script:
        floor = self._floor()
        if self.perch or abs(self.here.y() - floor) > 2 * self.size:
            area, side = self._area(), self.rng.choice((-1, 1))
            x = self.here.x() + side * 62 * self.size
            if not area.left() + 50 * self.size < x < area.right() - 50 * self.size:
                x = self.here.x() - side * 62 * self.size
            yield from self._leap(None, QPoint(x, floor), 0)

    def _climb(self) -> Script:
        """Jump to another place within reach, walking up to it first if needed."""
        size, options = self.size, []
        for key, spot, sink in self._perches():
            away = spot - self.here
            if away.manhattanLength() < 20 * size:
                continue
            base = self.here.y() if self.perch else self._floor()
            if base - spot.y() > HIGHEST_JUMP * size:
                continue
            if self.perch and abs(away.x()) > LONGEST_JUMP * size:
                continue
            options.append((key, spot, sink))
        if not options:
            yield from self._get_down()
            return
        key, spot, sink = self.rng.choice(options)
        if not self.perch:
            side = 1 if self.here.x() < spot.x() else -1
            gap = 20 if spot.y() > self._floor() - 30 * size else 58
            yield from self._walk_to(spot.x() - side * gap * size)
        yield from self._leap(key, spot, sink)

    # Activities

    def _gaze(self) -> int:
        """It watches the pointer when that is near, and a tool in your hand always."""
        away = QCursor.pos() - self.here
        if self.desktop.held or away.manhattanLength() < 260 * self.size:
            side = 0 if abs(away.x()) < 30 * self.size else 1 if away.x() > 0 else -1
            return side * self.facing
        return self.rng.choice((-1, 0, 0, 1))

    def _rest(self, name: str, seconds: float) -> Script:
        """Awake but calm: look around, blink, twitch an ear, flick the tail."""
        while seconds > 0:
            frame, gaze = 0, self._gaze()
            eyes = "wide" if self.desktop.held and self.rng.random() < 0.6 else "open"
            wait = self.rng.uniform(1.0, 2.8)
            yield Pose(name, frame, eyes, gaze), round(wait * 1000)
            seconds -= wait
            what = self.rng.random()
            if what < 0.4:
                yield Pose(name, frame, "closed"), 130
            elif what < 0.6:
                yield Pose(name, frame, eyes, gaze, ear=True), 140
            elif what < 0.85 and name == "sit":
                for tail in (1, 2, 3, 0):
                    yield Pose(name, tail, eyes, gaze), 170

    def _sit(self, seconds: float) -> Script:
        yield from self._rest("sit", seconds)

    def _loaf(self) -> Script:
        yield from self._rest("loaf", self.rng.uniform(15, 50))

    def _nap(self) -> Script:
        yield Pose("loaf", 0, "closed"), 1800
        for breath in range(self.rng.randrange(40, 140)):
            yield Pose("sleep", breath % 2, "closed", ear=self.rng.random() < 0.03), 1300
        yield Pose("loaf", 0, "closed"), 900
        if not self.sink:
            yield Pose("stretch", 0, "closed"), 1500

    def _groom(self) -> Script:
        for lick in range(self.rng.randrange(10, 24)):
            yield Pose("groom", lick % 2, "closed"), 300

    def _find(self, kind: str):
        pieces = [p for p in self.desktop.data.furniture if p.kind == kind]
        return self.rng.choice(pieces) if pieces else None

    def _use_scratcher(self) -> Script:
        piece = self._find("scratcher")
        yield from self._get_down()
        item = self.desktop.furniture_items.get(piece.id)
        if item is None:
            return
        middle = item.pos().x() + KINDS["scratcher"].width // 2 * self.size
        side = 1 if self.here.x() < middle else -1
        yield from self._walk_to(middle - side * 34 * self.size)
        if abs(abs(middle - self.here.x()) - 34 * self.size) > 6 * self.size:
            return  # it was moved, or stands too close to the edge
        self._face(middle)
        for scratch in range(self.rng.randrange(8, 16)):
            yield Pose("scratch", scratch % 2), 210

    def _chase_ball(self) -> Script:
        piece = self._find("ball")
        yield from self._get_down()
        wide = KINDS["ball"].width * self.size
        for _ in range(self.rng.randrange(2, 5)):
            ball = self.desktop.furniture_items.get(piece.id)
            if ball is None:
                return
            middle = ball.x() + wide // 2
            side = 1 if self.here.x() < middle else -1
            yield from self._walk_to(middle - side * 42 * self.size)
            self._face(middle)
            for wiggle in range(self.rng.randrange(3, 7)):
                yield Pose("play", 0 if wiggle % 2 else 1, "wide"), 190
            yield Pose("play", 0, "wide"), 60
            speed = side * self.rng.uniform(6, 13) * self.size
            area, turned = self._area(), 0.0
            while abs(speed) > 0.6 * self.size:
                ball = self.desktop.furniture_items.get(piece.id)
                if ball is None:
                    return
                x = ball.x() + round(speed)
                if not area.left() <= x <= area.right() - wide:
                    speed *= -0.6  # off the wall
                    x = max(area.left(), min(area.right() - wide, x))
                turned += speed / self.size
                ball.move(x, area.bottom() - 4 * self.size - KINDS["ball"].height * self.size)
                ball.set_sprite(self.desktop.ball_sprite(piece, turned))
                speed *= 0.9
                yield Pose("play", 0, "wide", gaze=1), 40

    def _live(self) -> Script:
        """Choose something to do, forever. Real cats rest most of the day, so does this one."""
        while True:
            if not self.perch and abs(self.here.y() - self._floor()) > 2 * self.size:
                yield from self._get_down()  # its perch was put away
            resting = {"nap": 3, "loaf": 4, "sit": 4, "groom": 2 if not self.sink else 0}
            if self.sink:
                resting["nap"] = 7
            active = {"climb": 3, "stroll": 3}
            if self._find("ball"):
                active["ball"] = 2
            if self._find("scratcher"):
                active["scratch"] = 1.5
            for choices in (active, resting):
                choice = self.rng.choices(list(choices), list(choices.values()))[0]
                yield Pose("loaf" if self.sink else "sit"), 300
                if choice == "nap":
                    yield from self._nap()
                elif choice == "loaf":
                    yield from self._loaf()
                elif choice == "sit":
                    yield from self._sit(self.rng.uniform(8, 25))
                elif choice == "groom":
                    yield from self._groom()
                elif choice == "climb":
                    yield from self._climb()
                elif choice == "ball":
                    yield from self._chase_ball()
                elif choice == "scratch":
                    yield from self._use_scratcher()
                else:
                    yield from self._get_down()
                    area = self._area()
                    yield from self._walk_to(self.rng.randint(area.left(), area.right()))
