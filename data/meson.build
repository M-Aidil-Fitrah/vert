install_data('default-presets.json', 'style.css', 'colors-dark.css', 'colors-light.css',
             install_dir: pkgdatadir)
install_subdir('logo', install_dir: pkgdatadir)
install_subdir('icons/hicolor', install_dir: datadir / 'icons')

desktop_file = configure_file(
  input: app_id + '.desktop.in',
  output: app_id + '.desktop',
  copy: true,
  install: true,
  install_dir: datadir / 'applications',
)

metainfo_file = configure_file(
  input: app_id + '.metainfo.xml.in',
  output: app_id + '.metainfo.xml',
  configuration: conf,
  install: true,
  install_dir: datadir / 'metainfo',
)

desktop_validate = find_program('desktop-file-validate', required: false)
if desktop_validate.found()
  test('validate-desktop', desktop_validate, args: [desktop_file])
endif

appstreamcli = find_program('appstreamcli', required: false)
if appstreamcli.found()
  test('validate-metainfo', appstreamcli, args: ['validate', '--no-net', metainfo_file])
endif

configure_file(
  input: app_id + '.service.in',
  output: app_id + '.service',
  configuration: conf,
  install: true,
  install_dir: datadir / 'dbus-1' / 'services',
)
