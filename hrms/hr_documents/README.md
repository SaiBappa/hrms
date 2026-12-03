# HR Documents

Employee contracts, HR policies (with ISO 27001 controls and acknowledgements), job descriptions,
AI drafting and the employee self-service page at `/my-documents`.

This used to be the standalone `hr_documents` app. It is now a module of HRMS. The doctypes, data,
reports, print formats and workflows are unchanged. Only the Python paths moved, from
`hr_documents.*` to `hrms.hr_documents.*`.

## Subscription switch

The module is sold separately, so each site has to be switched on. The switch is in
`site_config.json`, where only whoever runs the bench can change it:

```bash
bench --site <site> set-config -p enable_hr_documents 1   # 0 to switch off
bench --site <site> execute hrms.hr_documents.subscription.apply
```

`apply` also runs on every migrate and once a day. Running it by hand only makes the change show
up straight away.

| | On | Off |
|---|---|---|
| Desk sidebar, dock entry, workspace | shown (permissions apply) | hidden for every user |
| Forms, lists, reports, REST API | normal role permissions | refused (Administrator still bypasses permissions, as in all of Frappe) |
| `hrms.hr_documents.*` API methods | allowed | 403 |
| `/my-documents` | works | 404 |
| Daily job, Employee hook, seeding on migrate | run | skipped |

Switching off never deletes anything. Switching back on restores everything.

If `enable_hr_documents` is not set, a site counts as on only if it still lists the old
`hr_documents` app. New sites start switched off.

## Moving a site off the standalone app (one-time)

The patch `hrms.patches.v17_0.move_hr_documents_into_hrms` does the move during `bench migrate`.
It makes HRMS the owner of the "HR Documents" module and takes `hr_documents` out of the site's
installed apps. It does **not** uninstall the old app, because uninstalling would delete the doctypes
and their records. Sites that had the old app get `enable_hr_documents: 1`.

On the production bench, in one maintenance window:

1. Take a backup: `bench --site <site> backup --with-files`
2. Update hrms to the version that includes this module.
3. Remove `hr_documents` from `sites/apps.txt`. Leave its folder in `apps/` for now if you want an
   easy way back.
   **Never run `bench uninstall-app hr_documents` or `bench remove-app hr_documents`. Both delete
   the data.**
4. Run `bench --site <site> migrate` for each site, then `bench restart`.
5. Check: `bench --site <site> list-apps` no longer shows `hr_documents`, and **HR Documents**
   appears in the HRMS dock.

If step 3 is skipped, the patch stops the migrate with a clear message before changing anything,
and the site keeps running the old app.

After every site is migrated, you can delete `apps/hr_documents` and run
`bench pip uninstall hr_documents`.
