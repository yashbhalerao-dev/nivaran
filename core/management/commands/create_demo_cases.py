"""Fill an empty install with a small, clearly synthetic set of complaints that shows every behaviour: routine auto-resolution,
sensitive cases kept for a person, duplicate grouping, recurrence escalation, deadline alerts and escalation, photos and feedback."""
import io
import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw

from agents import chat, orchestrator, photos, sla
from agents import intake as intake_agent
from grievances.models import Attachment, Grievance, Status

POTHOLE_A = "Big pothole on the main road near Bhokar bus stand since last week, many bikes are slipping"
POTHOLE_B = "There is a big pothole on the main road near the Bhokar bus stand, bikes are slipping every day"
POTHOLE_C = "Big pothole on the main road near Bhokar bus stand, bikes are slipping every day, please repair it urgently"
HARASSMENT = "Some men keep following the girls near the college in Nanded and passing comments every day"
WIRE = "A live electric wire is lying open near the school in Biloli"
LIGHT = "Street light not working near Hadgaon bus stand for two weeks, the road is dark at night"
WATER = "No water supply in our lane in Kinwat for four days, tankers are not coming"
GARBAGE = "Garbage has not been collected in Deglur market area for a week and it smells badly"


def placeholder(seed: int, label: str, tweak: bool = False) -> bytes:
    """A synthetic picture, labelled as such, so no real person or place appears in demo data."""
    rnd = random.Random(seed)
    small = Image.new("RGB", (16, 12))
    small.putdata([(rnd.randrange(90, 240), rnd.randrange(60, 200), rnd.randrange(60, 200)) for _ in range(16 * 12)])
    im = small.resize((960, 720), Image.BICUBIC)
    d = ImageDraw.Draw(im)
    if tweak:
        d.rectangle((300, 260, 620, 460), fill=(31, 122, 58))
    d.rectangle((0, 660, 960, 720), fill=(32, 17, 43))
    d.text((24, 680), f"SYNTHETIC DEMO IMAGE - {label}", fill=(255, 183, 3))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return buf.getvalue()


class Command(BaseCommand):
    help = "Create a small set of synthetic demo complaints (safe to run on a fresh database; skips if demo data is already there)."

    def add_arguments(self, parser):
        parser.add_argument("--again", action="store_true", help="Create them even if demo complaints already exist")

    def file(self, text, who, mine=False, **over):
        """File one demo complaint. With mine=True it belongs to the demo citizen account, so that account's dashboard has complaints."""
        d = intake_agent.analyze(text).as_dict()
        d.update(over)
        if mine and self.citizen is not None:
            p = self.citizen.profile
            contact = {"name": self.citizen.get_full_name(), "email": self.citizen.email, "phone": p.phone, "consent": True}
            return orchestrator.create_grievance(d, contact=contact, channel="demo", session_id=f"demo-{who}", citizen=self.citizen)
        contact = {"name": f"Demo Reporter {who}", "email": f"reporter{who}@example.org", "phone": "", "consent": True}
        return orchestrator.create_grievance(d, contact=contact, channel="demo", session_id=f"demo-{who}")

    def age(self, g, days, sla_days=None):
        """Move a complaint back in time so deadline behaviour can be shown without waiting."""
        now = timezone.now()
        due = g.due_at - (g.created_at - (now - timedelta(days=days))) if g.due_at else None
        Grievance.objects.filter(pk=g.pk).update(created_at=now - timedelta(days=days), **({"due_at": due} if due else {}))
        g.refresh_from_db()

    def close(self, g, days_ago, rating=None, took=3):
        if g.status == Status.RESOLVED_PENDING:
            chat.citizen_confirm_resolution(g)
        Grievance.objects.filter(pk=g.pk).update(created_at=timezone.now() - timedelta(days=days_ago + took), resolved_at=timezone.now() - timedelta(days=days_ago))
        if rating:
            Grievance.objects.filter(pk=g.pk).update(feedback_rating=rating, feedback_at=timezone.now() - timedelta(days=days_ago))

    def handle(self, *args, **opts):
        if not opts["again"] and Grievance.objects.filter(channel="demo").exists():
            self.stdout.write("Demo complaints already exist; use --again to add them once more.")
            return
        out = {}
        from django.contrib.auth import get_user_model

        self.citizen = get_user_model().objects.filter(username="citizen@nivaran.demo").first()  # made by create_demo_users
        # history for the recurrence rule: three earlier, closed reports of the same street light
        for i, (ago, stars) in enumerate([(70, 4), (55, 3), (40, 5)], start=1):
            old = self.file(LIGHT, f"hist{i}")
            self.close(old, ago, stars)
        # more closed cases so the public figures have enough to show
        for i, (ago, stars) in enumerate([(30, 5), (25, 4), (20, 4), (12, 5)], start=1):
            old = self.file(WATER if i % 2 else GARBAGE, f"closed{i}")
            self.close(old, ago, stars, took=2 + i % 3)

        # 1. routine: handled by the agents, waits for the citizen to confirm
        a = self.file(POTHOLE_A, "a", mine=True)
        try:
            photos.add_photo(a, kind=Attachment.BEFORE, raw=placeholder(5, "problem"), caption="Pothole near the bus stand")
        except photos.PhotoError:
            pass
        out["Routine, auto-resolved (waits for the citizen)"] = a.reference_no
        # 2. the same pothole reported by two more people: one incident, priority up by distinct reporters
        b = self.file(POTHOLE_B, "b")
        c = self.file(POTHOLE_C, "c")
        out["Duplicate of the pothole (grouped)"] = b.reference_no
        # 3. sensitive: never auto-closed, identity hidden
        out["Sensitive, kept for a person"] = self.file(HARASSMENT, "d", mine=True).reference_no
        out["Safety hazard, urgent person review"] = self.file(WIRE, "e", mine=True).reference_no
        # 4. recurrence: the fourth report of the same street light in 90 days
        out["Recurring problem (escalated)"] = self.file(LIGHT, "f").reference_no
        # 5. deadline behaviour
        w = self.file(WATER, "g", mine=True)
        self.age(w, 4)
        gb = self.file(GARBAGE, "h")
        self.age(gb, 11)
        swept = sla.run_checks()
        out["Deadline at risk (alert sent)"] = w.reference_no
        out["Past its deadline (escalated)"] = gb.reference_no
        a.refresh_from_db(), b.refresh_from_db(), c.refresh_from_db()
        self.stdout.write(self.style.SUCCESS(f"Created demo complaints. Deadline sweep: {swept}"))
        for label, ref in out.items():
            self.stdout.write(f"  {label:<48} {ref}")
