# Solenne: iced drinks landing page

A fictional café. Open `index.html` in any modern browser. No build step, server or internet connection is needed.

## Files
- `index.html`: page structure and navigation
- `styles.css`: the four colour themes, layout and text transitions
- `script.js`: drink copy, prices and the switching animation
- `assets/`: drink and ingredient images (3D renders made for this page)
- `fonts/`: Prata (headings) and Jost (text), both under the SIL Open Font License

## Editing
- Text and prices: the `DRINKS` object at the top of `script.js`
- Colours: the theme blocks at the top of `styles.css`, and the background gradients below them
- Drink images: replace the `.webp` files in `assets/` with transparent images of the same proportions (900 x 1404)

## Before going live
Prices, address, opening hours and the café story are placeholders. The order button does not place an order.

`assets/render-source.py` is the Blender script behind the images. The page does not use it.
