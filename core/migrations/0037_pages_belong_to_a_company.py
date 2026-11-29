"""Every LinkedIn page (accounts) and knowledge source belongs to a company, enforced by the database (NOT NULL).
0032 already gave every older row a company; any made since without one join it the same way first."""

from django.db import migrations, models


def assign_orphans(apps, schema_editor):
    Company = apps.get_model("core", "Company")
    Account = apps.get_model("core", "Account")
    KnowledgeSource = apps.get_model("core", "KnowledgeSource")
    if not (Account.objects.filter(company__isnull=True).exists() or KnowledgeSource.objects.filter(company__isnull=True).exists()):
        return
    home = Company.objects.filter(slug="avaibe").first() or Company.objects.order_by("id").first()
    if home is None:
        home = Company.objects.create(name="AVAIBE", slug="avaibe")
    Account.objects.filter(company__isnull=True).update(company=home)
    KnowledgeSource.objects.filter(company__isnull=True).update(company=home)
    # PostgreSQL: run the foreign-key checks for these updates now, not at the end ("pending trigger events")
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")


class Migration(migrations.Migration):
    dependencies = [("core", "0036_name_stored_once")]

    operations = [
        migrations.RunPython(assign_orphans, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="account",
            name="company",
            field=models.ForeignKey(
                db_column="company_id", on_delete=models.deletion.PROTECT, related_name="accounts", to="core.company"
            ),
        ),
        migrations.AlterField(
            model_name="knowledgesource",
            name="company",
            field=models.ForeignKey(
                db_column="company_id", on_delete=models.deletion.CASCADE, related_name="knowledge_sources", to="core.company"
            ),
        ),
    ]
