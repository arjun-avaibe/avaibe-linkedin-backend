"""Scheduled posting: an approved post can be set to go out on LinkedIn by itself at its planned time.

auto_publish turns it on; publish_attempted_at records the single attempt (a lost LinkedIn answer must never lead to a
second post); publish_error says why a scheduled post didn't go out, for the team to act on.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0046_linkedin_post_scope")]

    operations = [
        migrations.AddField(model_name="plannedpost", name="auto_publish", field=models.BooleanField(default=False)),
        migrations.AddField(model_name="plannedpost", name="publish_attempted_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name="plannedpost", name="publish_error", field=models.CharField(blank=True, default="", max_length=300)),
    ]
