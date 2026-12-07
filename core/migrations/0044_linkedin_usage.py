"""Counting the app's LinkedIn API calls (SyncRun: one row per sync or connection, with its calls per endpoint), keeping
LinkedIn's names for its codes so syncs don't fetch them every time (LinkedInName), and when a page last had a full
sync (one per UTC day; the others are quick)."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0043_linkedin_page_connection'),
    ]

    operations = [
        migrations.AddField(
            model_name='pageconnection',
            name='last_full_sync_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name='LinkedInName',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(max_length=20)),
                ('code', models.CharField(max_length=30)),
                ('name', models.CharField(max_length=200)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'db_table': 'linkedin_names',
                'constraints': [models.UniqueConstraint(fields=('kind', 'code'), name='linkedin_name_kind_code')],
            },
        ),
        migrations.CreateModel(
            name='SyncRun',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(max_length=10)),
                ('trigger', models.CharField(max_length=10)),
                ('status', models.CharField(max_length=10)),
                ('started_at', models.DateTimeField(db_index=True)),
                ('finished_at', models.DateTimeField(blank=True, null=True)),
                ('calls', models.PositiveIntegerField(default=0)),
                ('by_endpoint', models.JSONField(blank=True, default=dict)),
                ('throttled', models.PositiveIntegerField(default=0)),
                ('failed_calls', models.PositiveIntegerField(default=0)),
                ('error', models.CharField(blank=True, default='', max_length=300)),
                ('account', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='linkedin_runs', to='core.account')),
            ],
            options={
                'db_table': 'linkedin_sync_runs',
                'ordering': ['-started_at'],
            },
        ),
    ]
