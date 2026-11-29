"""Pages (accounts) and knowledge sources that never got a company join the AVAIBE company (or the first company).
Since everyone now works inside exactly one company, rows without a company would be invisible to every person."""

from django.db import migrations


def forwards(apps, schema_editor):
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


class Migration(migrations.Migration):
    dependencies = [("core", "0031_personal_details_optional_company")]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
