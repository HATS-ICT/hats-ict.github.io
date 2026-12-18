"""One clock for the score, transitions, captions and publishing checks."""

FPS = 30
END = 212.5
OUTRO = END - 8
# Chapters appear only inside the explainer. The opening and closing cards stay clear.
CHAPTERS = [
    (3.75, "Motivation"), (23.75, "Perspective"), (38.75, "Dataset"),
    (43.75, "Method"), (58.75, "Pairing"), (68.75, "Loss"),
    (83.75, "Benchmark"), (101.25, "Finding 1 · Self vs. other"),
    (120, "Ablation 1 · Pairing"), (135, "Ablation 2 · Timing"),
    (140, "Controls"), (151.25, "Finding 2 · Distance"),
    (163.75, "Finding 3 · Language"), (185, "Finding 4 · Control"),
    (200, ""),
]
# A slash is an optional line break. Asterisks indicate the phrase in accent ink.
CAPTIONS = [
    (3.75, "Imagine every teammate wearing a camera / during *the same play.*"),
    (8.75, "Line up those recordings in time / and you get *synchronized multi-ego video.*"),
    (13.75, "More robots and self-driving cars mean / *more recordings of the same events.*"),
    (18.75, "As multi-ego video becomes abundant, / what *self-supervised objective* can we use?"),
    (23.75, "An *egocentric* reference frame locates / objects relative to the observer."),
    (28.75, "An *allocentric* reference frame locates objects / relative to landmarks or one another."),
    (33.75, "Can *synchronized recordings* teach an agent / to locate unseen teammates?"),
    (38.75, "We synchronized *up to ten players’ videos* / per Counter-Strike 2 round."),
    (43.75, "A shared encoder and projector map / each clip to a *normalized embedding.*"),
    (48.75, "CECL aligns teammates’ embeddings / from the *same moment* in a round."),
    (53.75, "It pushes apart embeddings from / *different teams or different times.*"),
    (58.75, "Each row compares one clip / with *every other clip* in the batch."),
    (63.75, "Only *synchronized teammates* form positives. / Team and time supply the training signal."),
    (68.75, "We adapted *SigLIP’s pairwise sigmoid loss* / from image–text pairs to pairs of clips."),
    (73.75, "The model scales the *cosine similarity* / between embeddings and adds a bias."),
    (78.75, "*Positive pairs* get +1 and *negatives* get -1. / Self-pairs are excluded."),
    (83.75, "A *linear probe* reads the frozen encoder’s / embedding of one egocentric clip."),
    (88.125, "We parsed *game logs* to generate labels / for 33 benchmark tasks."),
    (92.5, "On *Mirage*, the observer occupies one region. / Teammates can occupy several."),
    (97.5, "Forecasts reach *5, 10 or 20 seconds* / beyond the clip."),
    (101.25, "On Mirage, CECL improved location forecasts / even *20 seconds ahead.*"),
    (107.5, "Location scores rose in *all 32 comparisons* / across teammates and opponents."),
    (113.75, "But all four encoders got worse / at estimating *the observer’s speed.*"),
    (120, "What makes a good positive pair? / Two versions of *one clip* helped little."),
    (125, "Pairing players from *different rounds* helped / when their side and round phase matched."),
    (130, "On nine unseen matches, / *synchronized teammates* worked best."),
    (135, "Pairing those teammates *10–20 seconds apart* / reduced the gain."),
    (140, "On the same region task, scores rose / for others and *barely changed for self.*"),
    (146.25, "Five-second forecasts improved even when / opponents *moved to new regions.*"),
    (151.25, "Even *distant teammates’ embeddings* / became more similar after alignment."),
    (157.5, "With a *27-second gap* between clips, / similarity ranking fell to chance."),
    (163.75, "CECL used *no text.* Did the words / SigLIP2 associates with a clip change?"),
    (168.75, "We tested *250 phrases* using / 43 prompt templates across three maps."),
    (173.75, "*Self-focused phrases fell* an average of / 20.7 places after adjustment for initial rank."),
    (178.75, "*Teammate phrases rose* / by 15.6 places on average."),
    (185, "In ViZDoom, two agents earn more / by *collecting armor together.*"),
    (190, "At *five million frames,* adding CECL / raised MAPPO’s return from 0.565 to 0.734."),
    (195, "Higher return for the same training budget / indicates *better sample efficiency.*"),
    (200, "CECL improved *location predictions for others* / but worsened *estimates of the observer’s speed.*"),
]
BEATS = [t for t, _ in CAPTIONS] + [OUTRO]


def caption_text(line):
    return line.replace(" / ", " ").replace("*", "")


if __name__ == "__main__":
    for (start, line), end in zip(CAPTIONS, BEATS[1:]):
        words = len(caption_text(line).split())
        read = end - start - .55
        print(f"{start:5.2f}  {words:2d} words, {read:4.2f}s, {words/read:4.2f} w/s   {caption_text(line)}")
        assert words <= 3.4 * read
