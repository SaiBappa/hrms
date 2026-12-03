import click
from frappe.commands import get_site, pass_context


@click.command("import-product-updates")
@click.option("--since", help="Only commits after this date or git date expression (default: since the last import)")
@click.option("--publish", is_flag=True, default=False, help="Publish immediately instead of creating drafts")
@click.option("--app", default="hrms", help="App whose git history to read")
@click.option("--dry-run", is_flag=True, default=False, help="Show what would be imported without saving")
@pass_context
def import_product_updates(context, since=None, publish=False, app="hrms", dry_run=False):
	"""Create What's New entries from feat:/fix:/perf: git commits."""
	import frappe

	from hrms.hr.doctype.product_update.product_update import import_from_git

	site = get_site(context)
	frappe.init(site=site)
	frappe.connect()
	try:
		created = import_from_git(since=since, publish=publish, app=app, dry_run=dry_run)
		if not dry_run:
			frappe.db.commit()
	finally:
		frappe.destroy()

	verb = "Would import" if dry_run else "Imported"
	state = "published" if publish else "draft"
	click.echo(f"{verb} {len(created)} {state} Product Update(s)")
	for entry in created:
		click.echo(f"  {entry['release_date']}  [{entry['update_type']}]  {entry['title']}")


commands = [import_product_updates]
