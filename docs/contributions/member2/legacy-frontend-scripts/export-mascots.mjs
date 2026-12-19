import { writeFile } from 'node:fs/promises'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

// Keep editable standalone assets in sync with the inline React artwork.
const vite = await createServer({ server: { middlewareMode: true, hmr: false, watch: null }, appType: 'custom' })
try {
  const { Mascot, mascotNames } = await vite.ssrLoadModule('/src/components/mascots/Mascot.jsx')
  const { Doodle, doodleNames } = await vite.ssrLoadModule('/src/components/mascots/Doodle.jsx')
  for (const pose of mascotNames) await save('mascots', pose, createElement(Mascot, { pose }))
  for (const name of doodleNames) await save('doodles', name, createElement(Doodle, { name }))
} finally {
  await vite.close()
}

async function save(folder, name, element) {
  const svg = renderToStaticMarkup(element).replaceAll('><', '>\n<')
  await writeFile(new URL(`../public/assets/${folder}/${name}.svg`, import.meta.url), svg + '\n')
}
