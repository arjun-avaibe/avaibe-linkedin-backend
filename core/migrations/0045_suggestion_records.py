"""Suggestion tracking: the team's decisions are now Implemented / Not implemented / Later (were Done / Dismissed /
Later), and a lasting record of implemented and not-implemented suggestions (SuggestionRecord) keeps what they said,
the page's numbers before, and the team's verdict, after the suggestion itself is gone. Existing decisions keep their
meaning: done -> implemented, dismissed -> not_implemented. They get no record (their title and numbers weren't kept)."""


import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


RENAMES = {"done": "implemented", "dismissed": "not_implemented"}


def rename(apps, schema_editor, mapping=RENAMES):
    Decision = apps.get_model("core", "SuggestionDecision")
    for old, new in mapping.items():
        Decision.objects.filter(status=old).update(status=new)


def rename_back(apps, schema_editor):
    rename(apps, schema_editor, {v: k for k, v in RENAMES.items()})


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0044_linkedin_usage'),
    ]

    operations = [
        migrations.CreateModel(
            name='SuggestionRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('key', models.CharField(max_length=120)),
                ('title', models.CharField(max_length=300)),
                ('area', models.CharField(blank=True, default='', max_length=30)),
                ('status', models.CharField(max_length=20)),
                ('decided_at', models.DateTimeField()),
                ('before', models.JSONField(blank=True, default=dict)),
                ('verdict', models.CharField(blank=True, max_length=20, null=True)),
                ('note', models.CharField(blank=True, default='', max_length=500)),
                ('verdict_at', models.DateTimeField(blank=True, null=True)),
                ('account', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='suggestion_records', to='core.account')),
                ('decided_by', models.ForeignKey(blank=True, db_column='decided_by', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
                ('verdict_by', models.ForeignKey(blank=True, db_column='verdict_by', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'db_table': 'suggestion_records',
                'ordering': ['-decided_at'],
                'indexes': [models.Index(fields=['account', 'key'], name='suggestion_record_key')],
            },
        ),
        migrations.RunPython(rename, rename_back),
    ]
