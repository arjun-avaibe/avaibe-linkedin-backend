"""Leads work for any market, not only the UAE: value_aed becomes value (in the company's own currency, from its
market profile) and in_uae becomes in_target_market. Renames only; every stored value is kept."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0040_remove_experiments'),
    ]

    operations = [
        migrations.RenameField(
            model_name='lead',
            old_name='in_uae',
            new_name='in_target_market',
        ),
        migrations.RenameField(
            model_name='lead',
            old_name='value_aed',
            new_name='value',
        ),
    ]
