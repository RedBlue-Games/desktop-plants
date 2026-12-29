# Art guide

What good pixel-art sources teach, and what it means for this game. In our own words; follow the links for the originals.

## To fix

| What we do now | What the sources say | Change |
| --- | --- | --- |
| At 125% Windows scaling, art pixels come out 3, 2, 3, 2 screen pixels wide | All art pixels on screen should have one size [1] | Size sprites in real screen pixels, as rooms already do |
| Rugs and floorboard rows shrink toward the back, while board joints and furniture don't | Vanishing lines are perspective, parallel lines are a view; don't mix them by accident [2] | Rugs with parallel sides, floorboard rows of equal height |
| The brick wall shows every brick | Show groups of bricks and leave calm areas between them [3] | Only scattered groups of bricks |
| Basil and *Echeveria* are crowded with outlines | Imply a leafy mass with a few similar clusters; too much variety is noise [4] | Shade the plant as one mass, then define only the front leaves |
| The walking cat's shoulders and hips rise together | They rise and fall in opposition, by equal amounts [5] | Offset them by half a step |
| Shadows only touch the ground under an object | Cast shadows add depth to simple sprites [6] | Try soft shadows on the wall and floor |

## Keep

- Whole-number scaling, one art pixel size, one palette, light from the upper left.
- Breathing moves a whole pixel. Sub-pixel animation (shifting colors instead of shapes) suits large sprites and has to be used in every pose, or the others look different [7].
- Strong key poses matter more than many frames. Every frame needs clean clusters, because loops make mistakes obvious [8].
- Equal stride for front and hind legs, or the body seems to stretch [5].

## Ideas

- A light breeze: move clumps of leaves one pixel, one after another, about 0.2 seconds per frame [9]. Rarely, to stay calm and save power.
- Mood comes mostly from light color: warm for evening lamps, cool for night [6].

## Sources

1. Thomas Feichtmeir (Cyangmou), *"Pixel-perfect" has no meaning*, PDF essay
2. Thomas Feichtmeir, [*Isometric games don't exist*](https://cyangmou.itch.io/isometric-games-dont-exist), free chart collection
3. SLYNYRD, [Texture](https://www.slynyrd.com/blog/2018/2/15/pixelblog-2-texture)
4. SLYNYRD, [Plant Life](https://www.slynyrd.com/blog/2019/3/7/pixelblog-15-plant-life) and [Top Down Trees](https://www.slynyrd.com/blog/2023/5/22/pixelblog-44-top-down-trees)
5. SLYNYRD, [Motion Cycles](https://www.slynyrd.com/blog/2020/1/23/pixelblog-25-motion-cycles), with a four-legged walk
6. SLYNYRD, [Light and Shadow](https://www.slynyrd.com/blog/2018/6/15/pixelblog-6-light-and-shadow)
7. Bradley Oberg, [Sub-Pixel Animation](https://someanimatorwannabe.substack.com/p/animator-techniques-sub-pixel-animation), and a [Pixel Joint critique](https://pixeljoint.com/forum/printer_friendly_posts.asp?TID=16389)
8. SLYNYRD, [Intro to Animation](https://www.slynyrd.com/blog/2018/8/19/pixelblog-8-intro-to-animation)
9. SLYNYRD, [Wind Effects](https://www.slynyrd.com/blog/2021/7/16/pixelblog-33-wind-effects)

Also useful: Pixel Parmesan on [anti-aliasing](https://pixelparmesan.com/blog/anti-aliasing-fundamentals-for-pixel-artists), [resolution](https://pixelparmesan.com/blog/choosing-the-right-resolution-for-your-pixel-art) and [color](https://pixelparmesan.com/blog/color-theory-for-pixel-artists-its-all-relative), and Tuts+ on [walking four-legged animals](https://design.tutsplus.com/tutorials/how-to-animate-a-four-legged-animal-walking--cms-26789).
