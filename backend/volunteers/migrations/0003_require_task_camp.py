from django.db import migrations, models
import django.db.models.deletion

def populate_task_camp(apps,schema_editor):
    Task=apps.get_model("volunteers","VolunteerTask")
    for task in Task.objects.using(schema_editor.connection.alias).filter(camp__isnull=True).select_related("assignment"):
        if not task.assignment_id:
            raise RuntimeError("Task has no assignment or camp; cannot migrate.")
        task.camp_id=task.assignment.camp_id
        task.save(update_fields=["camp"],using=schema_editor.connection.alias)

class Migration(migrations.Migration):
    dependencies = [("volunteers","0002_remove_volunteertask_rc_volunteer_task_status_valid_and_more")]
    operations = [
        migrations.RunPython(populate_task_camp,migrations.RunPython.noop),
        migrations.AlterField(model_name="volunteertask",name="camp",field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="task_pool",to="camps.camp")),
        migrations.AddConstraint(model_name="volunteertask",constraint=models.CheckConstraint(condition=~models.Q(status="available",priority="critical"),name="rc_task_critical_direct_only")),
    ]
