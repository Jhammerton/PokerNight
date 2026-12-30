# Photo-assisted completed-hand entry

On your phone, open the [local Wi-Fi address](live.md#connect-phones) in Safari or Chrome. Choose **Hand analysis → Enter a hand → Read cards from photo → Take photo**. Aim the rear camera straight down at the cards and accept the shot. Tap **Retake photo** to try again. Some browsers show a menu first. Choose the camera option. The phone processes the shot directly.

Open **Hand analysis → Enter a hand → Read cards from photo**. Use **Try sample photo** for a two-card example. Its ground truth, left to right, is J♥ and 7♣. Review each numbered label, correct it if needed, select the destination seat and confirm. The same workflow accepts three to five board cards in deal order. Add missing cards, remove false detections or move cards earlier before confirming. Closing the dialog discards the draft.

For a phone photo, arrange upright, separated white cards in one row on a dark surface. The browser decodes JPEG, PNG or WebP locally. It scales the longest edge to at most 1,200 pixels, finds bright connected regions, estimates orientation and reads the corner symbols with a small neural network. It can check the opposite corner when an index is unclear. Only confirmed card codes enter the hand form. Saving the completed review uses the existing review API. The importer stores no raw images.

## Reproduce the v0.6 template baseline

From the repository root, use Python 3.11 and Node 24.

```sh
python -m pip install -r experiments/requirements.txt
python -m experiments.vision_data
node experiments/vision_benchmark.mjs
```

The generator writes synthetic scenes and annotations to `runs/vision`, plus the reference templates and sample image used by the app. The benchmark runs the original template recognizer and writes calibration values and [per-card results](../experiments/vision-results.json). Reference, calibration and test sets use distinct font styles as deck proxies. Each seeded capture session belongs to one split. Confidence estimates pool calibration predictions by similarity score with add-one smoothing.

| Synthetic test condition | Correct / visible cards | Label precision | Card recall | Entire row correct |
| --- | ---: | ---: | ---: | ---: |
| Clear | 114 / 149 | 77.6% | 76.5% | 22 / 48 |
| Glare | 43 / 154 | 32.6% | 27.9% | 3 / 48 |
| Occlusion | 41 / 170 | 53.9% | 24.1% | 0 / 48 |
| Overall | 198 / 473 | 55.8% | 41.9% | 25 / 144 |

Precision counts correct labels among the 355 nonempty predictions. Recall includes missed and unlabeled cards. A correct label requires a bounding box containing the annotated center and the correct rank and suit. Each annotation can match once. Expected calibration error across emitted labels was 0.034. The test covers three held-out synthetic deck styles. See the v0.10 results below for photographs of physical cards.

## Neural scanner in v0.10.0

The scanner estimates the white level of the scene, finds separated faces and samples compact corner indices from both ends. For tilted cards it estimates four corners from the outline. A wider crop handles large indices. The browser scores normalized 16 × 20 binary glyphs through a 48-unit ReLU layer and 17 outputs. It restricts the softmax to ranks or suits, multiplies the two probabilities and maps that score to empirical accuracy on the synthetic calibration split. Treat displayed percentages as synthetic estimates. Check the proposed labels and order before confirming.

PyTorch training uses 5,440 synthetic glyphs from three reference fonts and additional drawn variants of clubs, threes and tens. Augmentation varies rotation, aspect ratio, sampling density, blur and threshold. Training uses seed 805, 24 epochs of AdamW and per-layer signed 8-bit weight quantization. Inference runs locally using the exported weights.

| Same 144 synthetic scenes | Template recall | Neural recall | Neural exact rows |
| --- | ---: | ---: | ---: |
| Clear | 76.5% | 84.6% | 29 / 48 |
| Glare | 27.9% | 68.2% | 17 / 48 |
| Occlusion | 24.1% | 30.6% | 0 / 48 |
| Overall | 41.9% | 59.8% | 46 / 144 |

The new pipeline labeled 283 of 473 cards correctly across 377 predictions. Precision was 75.1% and expected calibration error was 0.044. These are regression benchmarks reused during development. Changes include both segmentation and classification. [Detailed synthetic metrics](../experiments/neural-results.json)

### Physical photographs

I used the [single-card dataset and seven test scenes from kentdoan/playing-card-recognition](https://github.com/kentdoan/playing-card-recognition/tree/1ab82698b58cc32fbd60166870838aa33161e458) for development checks. The images informed cropping and rotation changes. Model fitting used synthetic samples. The physical set has repeated cards, limited backgrounds and no verified split by physical deck or capture session. Independent device and deck validation remains open.

| Offline JPEG pipeline | Template | Neural |
| --- | ---: | ---: |
| Exactly one correct label on a single-card image | 3 / 52 | 47 / 52 |
| Card identities recovered in multi-card scenes | 1 / 34 | 22 / 34 |
| Complete multi-card sets | 0 / 7 | 2 / 7 |

Passing the original JPEGs through the production UI in desktop Chrome with a mobile viewport yielded 45/52 correct single cards, 21/34 recovered identities and 2/7 complete sets. The browser uses its own image decoder and canvas resizing. This test exercises photo selection and recognition. Physical phone camera capture still needs validation.

For multi-card photos, manually transcribed labels are compared as unordered sets. A hit counts each expected identity once anywhere in the photo. Extra, duplicate and blank predictions prevent exact matches. This measures label recovery across a scene. It does not assess localization or deal order. [Physical results and individual predictions](../experiments/physical-results.json)

### Reproduction

Install the [CPU training environment](../README.md#train-on-cpu) and Node 24. From the repository root, generate the synthetic scenes, fit the network, then regenerate the calibration and results.

```sh
python -m experiments.vision_data
python -m experiments.vision_train
node experiments/vision_benchmark.mjs --neural
```

For the physical comparison, point the following commands at the source checkout identified above. The photo preparation step applies EXIF orientation and resizes to a maximum edge of 1,200 pixels with Pillow. Results can vary with JPEG decoding and browser resampling. Only metrics and predictions are committed.

```sh
python -m experiments.vision_photos ../playing-card-recognition/dataset --scenes ../playing-card-recognition/test
node experiments/vision_photos.mjs
```
