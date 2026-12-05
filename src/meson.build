install_subdir('vert',
  install_dir: pkgdatadir,
  exclude_files: ['buildconfig.py.in'],
  exclude_directories: ['__pycache__', 'engine/__pycache__', 'ui/__pycache__'],
)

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
