"""Wrong passwords are counted per email in auth_rate_events, like the limits per network, with the email stored only
as a keyed hash. auth_login_attempts (which kept plain emails) is dropped. The counters are short-lived (minutes to
an hour), so starting them afresh is harmless."""

from django.db import migrations, models


def clear_counters(apps, schema_editor):
    apps.get_model("core", "RateEvent").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0033_remove_profile_publishing")]

    operations = [
        migrations.RunPython(clear_counters, migrations.RunPython.noop),
        migrations.DeleteModel(name="LoginAttempt"),
        migrations.RemoveIndex(model_name="rateevent", name="auth_rate_kind_ip_time"),
        migrations.RenameField(model_name="rateevent", old_name="ip_hash", new_name="key_hash"),
        migrations.AddIndex(
            model_name="rateevent",
            index=models.Index(fields=["kind", "key_hash", "created_at"], name="auth_rate_kind_key_time"),
        ),
    ]
