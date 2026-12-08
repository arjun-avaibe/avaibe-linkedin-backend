"""Post now: keep which permissions LinkedIn gave when a page was connected (PageConnection.scopes), so the app knows
whether it may post as the page. Existing connections start empty: posting needs the page connected again."""


from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0045_suggestion_records'),
    ]

    operations = [
        migrations.AddField(
            model_name='pageconnection',
            name='scopes',
            field=models.CharField(blank=True, default='', max_length=300),
        ),
    ]
