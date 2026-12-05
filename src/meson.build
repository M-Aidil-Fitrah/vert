vert_sources = files(
  'vert/__init__.py',
  'vert/config.py',
  'vert/deps.py',
  'vert/i18n.py',
  'vert/main.py',
  'vert/mime.py',
  'vert/naming.py',
  'vert/presets.py',
)

install_data(vert_sources, install_dir: pkgdatadir / 'vert')

configure_file(
  input: 'vert/buildconfig.py.in',
  output: 'buildconfig.py',
  configuration: conf,
  install: true,
  install_dir: pkgdatadir / 'vert',
)

configure_file(
  input: 'vert.in',
  output: 'vert',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)
