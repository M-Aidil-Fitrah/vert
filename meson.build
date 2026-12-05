project('vert',
  version: '0.4.0',
  meson_version: '>= 1.0',
  license: 'GPL-3.0-or-later',
)

app_id = 'io.github.M_Aidil_Fitrah.Vert'

python = import('python').find_installation('python3')
i18n = import('i18n')

prefix = get_option('prefix')
datadir = prefix / get_option('datadir')
bindir = prefix / get_option('bindir')
localedir = prefix / get_option('localedir')
pkgdatadir = datadir / meson.project_name()

conf = configuration_data()
conf.set('VERSION', meson.project_version())
conf.set('APP_ID', app_id)
conf.set('PKGDATADIR', pkgdatadir)
conf.set('LOCALEDIR', localedir)
conf.set('BINDIR', bindir)
conf.set('PREFIX', prefix)
conf.set('PYTHON', python.full_path())

install_data('CHANGELOG.md', install_dir: pkgdatadir)

subdir('data')
subdir('src')
subdir('po')

configure_file(
  input: 'nautilus/vert_nautilus.py.in',
  output: 'vert_nautilus.py',
  configuration: conf,
  install: true,
  install_dir: datadir / 'nautilus-python' / 'extensions',
)
