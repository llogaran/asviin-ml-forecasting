import js from '@eslint/js'
import pluginVue from 'eslint-plugin-vue'

// `essential` (correctness only) + prettier (formatting): the vue/recommended
// layout rules fight with prettier's line wrapping, so formatting is
// delegated entirely to prettier (`npm run format`).
export default [
  js.configs.recommended,
  ...pluginVue.configs['flat/essential'],
  {
    ignores: ['dist/**', 'node_modules/**'],
  },
  {
    rules: {
      'vue/multi-word-component-names': 'off', // views are single-purpose
    },
  },
]
