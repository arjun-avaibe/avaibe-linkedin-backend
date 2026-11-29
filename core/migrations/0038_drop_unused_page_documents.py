"""Page documents nothing reads any more: "member_totals" (founder analytics from the profile sync, removed) and
"last_imports" (when each LinkedIn export was last imported; no screen shows it)."""

from django.db import migrations


def drop(apps, schema_editor):
    apps.get_model("core", "AccountDoc").objects.filter(kind__in=["member_totals", "last_imports"]).delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0037_pages_belong_to_a_company")]

    operations = [migrations.RunPython(drop, migrations.RunPython.noop)]
