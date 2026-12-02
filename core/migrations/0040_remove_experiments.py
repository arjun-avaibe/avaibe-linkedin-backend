"""Remove tests on suggestions (phase 1 of the learning loop, migration 0039): drops the experiments and
experiment_posts tables. Only those tables change."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0039_experiments'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='experiment',
            name='uniq_running_test_per_suggestion',
        ),
        migrations.DeleteModel(
            name='Experiment',
        ),
    ]
