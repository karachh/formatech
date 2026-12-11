from django.db import migrations, models


class Migration(migrations.Migration):
    """Troca "capacitado" pelas duas etapas da Formação para Formadores.

    Quem estava marcado como capacitado passa a ter a etapa 1 concluída.
    """

    dependencies = [
        ("cadastros", "0001_initial"),
    ]

    operations = [
        migrations.RenameField(model_name="formador", old_name="capacitado", new_name="ff1"),
        migrations.AlterField(
            model_name="formador",
            name="ff1",
            field=models.BooleanField(default=False, verbose_name="formação para formadores 1"),
        ),
        migrations.AddField(
            model_name="formador",
            name="ff2",
            field=models.BooleanField(default=False, verbose_name="formação para formadores 2"),
        ),
    ]
