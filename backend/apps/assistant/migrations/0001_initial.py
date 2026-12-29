import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='AIToolExecution',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('company_id', models.BigIntegerField()),
                ('user_id', models.BigIntegerField()),
                ('membership_id', models.BigIntegerField()),
                ('request_id', models.UUIDField(unique=True)),
                ('intent', models.CharField(max_length=32)),
                ('created', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('input_tokens', models.PositiveIntegerField(default=0)),
                ('output_tokens', models.PositiveIntegerField(default=0)),
            ],
        ),
        migrations.CreateModel(
            name='AIAuditLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('company_id', models.BigIntegerField()),
                ('user_id', models.BigIntegerField()),
                ('outcome', models.CharField(max_length=32)),
                ('created', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('execution', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to='assistant.aitoolexecution')),
            ],
        ),
    ]
