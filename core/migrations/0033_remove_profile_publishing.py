"""Publishing to a personal LinkedIn profile is removed (the app works with company pages, which are posted by hand
and marked as posted). The stored LinkedIn connections, their encrypted tokens and the OAuth state go with it.

Planned posts: draft -> approved -> published. Posts left "publishing", "failed" or "missed" by the old automatic
publishing go back to draft, so the team can approve and post them by hand.
"""

from django.db import migrations, models


def forwards(apps, schema_editor):
    PlannedPost = apps.get_model("core", "PlannedPost")
    PlannedPost.objects.filter(status__in=["publishing", "failed", "missed"]).update(status="draft", approved_at=None)
    # PostgreSQL: run the foreign-key checks for these updates now, not at the end ("pending trigger events")
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")


class Migration(migrations.Migration):
    dependencies = [("core", "0032_assign_orphan_pages")]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
        migrations.DeleteModel(name="LinkedInConnection"),
        migrations.DeleteModel(name="OAuthState"),
        migrations.RemoveField(model_name="plannedpost", name="visibility"),
        migrations.RemoveField(model_name="plannedpost", name="error"),
        migrations.RemoveField(model_name="plannedpost", name="retry_at"),
        migrations.RemoveField(model_name="plannedpost", name="attempts"),
        migrations.AlterField(
            model_name="plannedpost",
            name="status",
            field=models.CharField(
                choices=[("draft", "draft"), ("approved", "approved"), ("published", "published")],
                db_index=True,
                default="draft",
                max_length=20,
            ),
        ),
    ]
