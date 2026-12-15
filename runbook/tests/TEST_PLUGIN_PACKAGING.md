# TEST_PLUGIN_PACKAGING — the plugin and the bundle

Add tests here when: you change a manifest, a hook path, the icon or a file the DSH bundle ships.

The checks are structural on purpose: the manifest names the package version, every
`${CLAUDE_PLUGIN_ROOT}` path exists, the marketplace lists the plugin, the icon is a square PNG in the
directory's size limits, the README's version badge names the same version, both hosts register the `PostToolUse` marker and
the Stop hook, and the DSH bundle names the same version and ships what it lists.
