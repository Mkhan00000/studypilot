"""Create the two demo files in sample_data/.

Run from the project root:  python scripts/make_samples.py
Needs the dev requirements (reportlab). The generated files are committed, so
you only need this script if you want to change the sample notes.
"""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"

# (title, [paragraphs or "- bullets"]) -- one entry per PDF page
ML_NOTES = [
    ("What Is Machine Learning?", [
        "Machine learning is a way of building programs that improve at a task by learning from data, instead of following rules written by hand. A spam filter is a classic example. Nobody can list every phrase a spammer might use, but a model can learn the difference from thousands of emails already marked as spam or not spam.",
        "There are three main types of machine learning.",
        "- Supervised learning uses labelled data. Each training example comes with the correct answer. Predicting a house price is regression, because the output is a number. Deciding whether an email is spam is classification, because the output is a category.",
        "- Unsupervised learning uses data with no labels. The algorithm looks for structure by itself. Grouping customers by shopping habits with k-means clustering is an example.",
        "- Reinforcement learning trains an agent by trial and error. The agent takes actions in an environment and receives rewards or penalties. Game-playing programs are often trained this way.",
        "The inputs to a model are called features, and the answer we want to predict is called the target or label. For a house, the features might be floor area, number of bedrooms and distance to the city centre. The target is the price.",
    ]),
    ("Training, Validation and Test Sets", [
        "A model must be judged on data it has never seen. If we test it on the training data, it can score well just by memorising the answers, like a student who saw the exam paper the night before.",
        "We therefore split the data into three parts.",
        "- The training set, often about 70 percent, is used to fit the model.",
        "- The validation set, often about 15 percent, is used to compare models and tune hyperparameters.",
        "- The test set, often about 15 percent, is used once at the very end to estimate real-world performance.",
        "A hyperparameter is a setting chosen by the developer before training, such as the learning rate or the depth of a decision tree. A parameter is a value the model learns from the data, such as a weight.",
        "Data leakage happens when information from the test set sneaks into training. A common mistake is to scale the whole dataset before splitting it, because the scaler has then already seen the test data. Always split first, then fit the scaler on the training set only.",
        "When data is scarce, k-fold cross-validation helps. The data is divided into k equal parts, and the model is trained k times, each time holding out a different part for validation. The k scores are then averaged. A common choice is k = 5 or k = 10.",
    ]),
    ("Linear Regression", [
        "Linear regression predicts a number by drawing the best straight line through the data. With one feature the model is y = wx + b, where w is the weight (the slope) and b is the bias (where the line crosses the vertical axis).",
        "To find the best line we need to measure how wrong a line is. The usual measure is the mean squared error, or MSE. For every example, take the difference between the prediction and the true value, square it, and then average over all examples. Squaring makes every error positive and punishes large errors much more than small ones.",
        "Worked example: suppose the true values are 3 and 5, and the model predicts 2 and 7. The errors are 1 and 2 in size. Squared, they are 1 and 4. The MSE is (1 + 4) / 2 = 2.5.",
        "Because errors are squared, linear regression is sensitive to outliers. A single house with a wrongly typed price can pull the whole line towards it. Mean absolute error, which averages the plain size of the errors, is less sensitive to outliers.",
        "Linear regression assumes that the relationship between the features and the target is roughly a straight line. When the true relationship is curved, the model will underfit.",
    ]),
    ("Gradient Descent", [
        "Gradient descent is the algorithm most models use to learn their weights. Imagine standing on a foggy hill and wanting to reach the valley. You cannot see the bottom, but you can feel which way the ground slopes under your feet. So you take a small step downhill, feel again, and repeat.",
        "The height of the hill is the loss, and your position is the current set of weights. The gradient points in the direction in which the loss increases fastest, so we move in the opposite direction. The update rule is: new weight = old weight - learning rate x gradient.",
        "Worked example: if the weight is 4, the gradient is 6 and the learning rate is 0.1, the new weight is 4 - 0.1 x 6 = 3.4.",
        "The learning rate controls the step size. If it is too small, training is very slow. If it is too large, the steps jump over the valley and the loss can bounce around or even grow.",
        "- Batch gradient descent uses the whole training set for every step. It is stable but slow on large datasets.",
        "- Stochastic gradient descent uses one random example per step. It is fast but noisy.",
        "- Mini-batch gradient descent uses a small group, often 32 to 256 examples. It is the usual choice in practice.",
        "One full pass through the training data is called an epoch.",
    ]),
    ("Overfitting and Regularisation", [
        "A model overfits when it learns the noise in the training data as well as the real pattern. The sign is a low training error together with a much higher validation error. A model underfits when it is too simple to capture the pattern, and then both errors are high.",
        "This is often described as the bias-variance trade-off. High bias means the model makes strong, wrong assumptions, which leads to underfitting. High variance means the model changes a lot when the training data changes slightly, which leads to overfitting.",
        "Ways to reduce overfitting include the following.",
        "- Collect more training data.",
        "- Use a simpler model or fewer features.",
        "- Stop training early, when the validation error starts to rise.",
        "- Add regularisation.",
        "Regularisation adds a penalty for large weights to the loss. L2 regularisation, also called ridge, adds the sum of the squared weights. It shrinks all weights towards zero but rarely makes them exactly zero. L1 regularisation, also called lasso, adds the sum of the absolute weights. It can push some weights to exactly zero, so it also acts as feature selection.",
        "The strength of the penalty is set by a hyperparameter called lambda. If lambda is zero there is no regularisation. If lambda is very large the model becomes too simple and underfits.",
    ]),
    ("Classification and Logistic Regression", [
        "Logistic regression is used for classification, despite its name. It first computes a weighted sum of the features, exactly like linear regression. It then passes the result through the sigmoid function, which squeezes any number into the range from 0 to 1. The output can be read as a probability.",
        "The sigmoid of 0 is 0.5. Large positive inputs give values close to 1, and large negative inputs give values close to 0.",
        "To turn the probability into a decision we choose a threshold, usually 0.5. If the predicted probability of spam is 0.83, the email is classified as spam. The threshold can be moved. A hospital screening test might use a low threshold, because missing a sick patient is worse than a false alarm.",
        "Logistic regression is trained by minimising the log loss, also called binary cross-entropy. Log loss punishes a model heavily when it is confident and wrong. Predicting 0.99 for an email that is not spam costs far more than predicting 0.6.",
        "The decision boundary of logistic regression is a straight line, or a flat plane when there are more features. It cannot separate classes that need a curved boundary unless we add new features.",
    ]),
    ("Evaluating Classifiers", [
        "Accuracy is the share of predictions that are correct. It is misleading when classes are imbalanced. If only 1 percent of transactions are fraud, a model that always says 'not fraud' is 99 percent accurate and completely useless.",
        "A confusion matrix counts four outcomes. True positives and true negatives are correct predictions. A false positive is a false alarm. A false negative is a missed case.",
        "- Precision = TP / (TP + FP). Of everything the model flagged, how much was right?",
        "- Recall = TP / (TP + FN). Of everything that should have been flagged, how much was found?",
        "- F1 score = 2 x precision x recall / (precision + recall). It is high only when both are high.",
        "Worked example: a fraud model flags 10 transactions and 8 of them are really fraud, so TP = 8 and FP = 2. It misses 8 other frauds, so FN = 8. Precision is 8 / 10 = 0.8. Recall is 8 / 16 = 0.5. F1 is 2 x 0.8 x 0.5 / 1.3, which is about 0.62.",
        "Raising the decision threshold usually increases precision and lowers recall. Which one matters more depends on the cost of each mistake. For a cancer screening test, recall matters most. For a spam filter, precision matters most, because losing a real email is worse than seeing one spam message.",
    ]),
    ("Decision Trees and Random Forests", [
        "A decision tree predicts by asking a series of yes or no questions, such as 'Is the income above 40,000?'. Each question splits the data into two groups. The tree keeps splitting until the groups are nearly pure, meaning that most examples in a group share the same label.",
        "To choose the best question, the algorithm measures impurity. The Gini impurity is 0 when a group contains only one class. For two classes it reaches its maximum of 0.5 when the group is split evenly. The chosen split is the one that reduces impurity the most.",
        "Decision trees are easy to explain and need little data preparation, because they do not need feature scaling. Their weakness is overfitting. A very deep tree can memorise the training set. Limiting the maximum depth or the minimum number of samples per leaf helps.",
        "A random forest trains many decision trees and combines their answers, by majority vote for classification or by averaging for regression. Each tree sees a random sample of the rows, drawn with replacement, which is called bootstrapping. Each split also considers only a random subset of the features. This makes the trees different from one another, so their individual mistakes tend to cancel out.",
        "Combining many models is called ensemble learning. A random forest usually has lower variance than a single tree, but it is harder to interpret.",
    ]),
]

# (title, [bullets], speaker notes) -- one entry per slide
NN_SLIDES = [
    ("Neural Networks: The Basics", ["Lecture 5: from a single neuron to a trained network"],
     "Today we build a neural network from the smallest piece upwards. By the end you should be able to explain a forward pass and say what backpropagation does."),
    ("The Artificial Neuron", [
        "Takes several inputs and multiplies each one by a weight",
        "Adds the results together, plus a bias",
        "Passes the total through an activation function",
        "output = activation(w1·x1 + w2·x2 + ... + b)"],
     "A weight says how much an input matters. The bias lets the neuron shift its output even when all inputs are zero. Example: inputs 1 and 2, weights 0.5 and 0.25, bias 0.1 gives 0.5 + 0.5 + 0.1 = 1.1 before the activation."),
    ("Activation Functions", [
        "Without them, a deep network is just one big linear function",
        "ReLU: returns the input if positive, otherwise 0",
        "Sigmoid: squeezes values between 0 and 1",
        "Tanh: squeezes values between -1 and 1",
        "Softmax: turns a list of scores into probabilities that add up to 1"],
     "ReLU is the default choice for hidden layers because it is cheap to compute and helps gradients flow. Softmax is used in the output layer when there are more than two classes."),
    ("Layers of a Network", [
        "Input layer: one node per feature",
        "Hidden layers: learn useful combinations of the features",
        "Output layer: gives the final prediction",
        "Deep learning means using many hidden layers"],
     "In a fully connected layer every neuron is linked to every neuron in the previous layer. A layer with 3 inputs and 4 neurons has 3 x 4 = 12 weights and 4 biases, so 16 parameters in total."),
    ("Forward Pass and Loss", [
        "Data flows from input to output to produce a prediction",
        "The loss function measures how wrong the prediction is",
        "Regression: mean squared error",
        "Classification: cross-entropy"],
     "The forward pass only makes a prediction. Nothing is learned until we work out how each weight contributed to the loss."),
    ("Backpropagation", [
        "Works out how much each weight contributed to the error",
        "Starts at the loss and moves backwards, layer by layer",
        "Uses the chain rule from calculus",
        "Gradient descent then uses these gradients to update the weights"],
     "Students often mix these up. Backpropagation calculates the gradients. Gradient descent uses them to change the weights. They are two separate steps."),
    ("Choosing an Optimiser", "TABLE",
     "Adam is a sensible first choice. Many researchers still prefer SGD with momentum for a final model because it can generalise slightly better."),
    ("The Vanishing Gradient Problem", [
        "Gradients shrink as they are passed back through many layers",
        "Early layers then learn very slowly, or not at all",
        "Common with sigmoid and tanh activations",
        "Fixes: ReLU, batch normalisation, residual connections"],
     "The largest possible slope of the sigmoid is 0.25. Multiply 0.25 by itself ten times and almost nothing is left. That is why deep sigmoid networks were so hard to train."),
    ("Preventing Overfitting with Dropout", [
        "Dropout switches off random neurons during training",
        "Typical rate: 0.2 to 0.5",
        "Stops neurons from relying too much on each other",
        "Switched off when making real predictions"],
     "Think of a group project where a random member is missing each day. Everyone has to understand the whole project. Other options are early stopping, weight decay and data augmentation."),
    ("Summary", [
        "Neuron = weighted sum + bias + activation",
        "Forward pass predicts, loss measures the error",
        "Backpropagation finds the gradients, the optimiser updates the weights",
        "ReLU and dropout make deep networks practical to train"],
     "Next week: convolutional neural networks for images."),
]
OPTIMISER_TABLE = [
    ("Optimiser", "Main idea", "Good for"),
    ("SGD", "Plain gradient steps", "Simple problems"),
    ("SGD with momentum", "Builds up speed in a steady direction", "Final tuning"),
    ("RMSProp", "Separate step size for each weight", "Recurrent networks"),
    ("Adam", "Momentum plus RMSProp", "A good default"),
]


def make_pdf(path: Path) -> None:
    ink = HexColor("#16233B")
    title = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=20, leading=25,
                           textColor=ink, spaceAfter=14, alignment=TA_LEFT)
    body = ParagraphStyle("b", fontName="Helvetica", fontSize=11, leading=16.5,
                          textColor=ink, spaceAfter=9)
    bullet = ParagraphStyle("l", parent=body, leftIndent=16, bulletIndent=4, spaceAfter=6)

    def decorate(canvas, doc):
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(HexColor("#5B6B84"))
        canvas.drawString(2.2 * cm, A4[1] - 1.3 * cm, "Machine Learning Foundations | Lecture Notes")
        canvas.drawRightString(A4[0] - 2.2 * cm, 1.2 * cm, f"Page {doc.page}")

    story = []
    for number, (heading, paragraphs) in enumerate(ML_NOTES):
        if number:
            story.append(PageBreak())
        story += [Paragraph(heading, title), Spacer(1, 2)]
        for text in paragraphs:
            if text.startswith("- "):
                story.append(Paragraph(text[2:], bullet, bulletText="•"))
            else:
                story.append(Paragraph(text, body))
    SimpleDocTemplate(
        str(path), pagesize=A4, title="Machine Learning Foundations", author="StudyPilot sample",
        leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2.2 * cm, bottomMargin=2 * cm,
    ).build(story, onFirstPage=decorate, onLaterPages=decorate)


def make_pptx(path: Path) -> None:
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    for number, (heading, content, notes) in enumerate(NN_SLIDES):
        slide = deck.slides.add_slide(deck.slide_layouts[0 if number == 0 else 5 if content == "TABLE" else 1])
        slide.shapes.title.text = heading
        slide.shapes.title.text_frame.paragraphs[0].font.color.rgb = RGBColor(0x16, 0x23, 0x3B)
        if content == "TABLE":
            rows, columns = len(OPTIMISER_TABLE), 3
            table = slide.shapes.add_table(
                rows, columns, Inches(1), Inches(2), Inches(11.3), Inches(4)).table
            for r, row in enumerate(OPTIMISER_TABLE):
                for c, value in enumerate(row):
                    table.cell(r, c).text = value
        else:
            frame = slide.placeholders[1].text_frame
            frame.text = content[0]
            for line in content[1:]:
                frame.add_paragraph().text = line
            for paragraph in frame.paragraphs:
                paragraph.font.size = Pt(24)
        slide.notes_slide.notes_text_frame.text = notes
    details = deck.core_properties  # python-pptx fills in its own author's name
    details.author = details.last_modified_by = "StudyPilot sample"
    details.title = "Neural Networks Basics"
    deck.save(str(path))


if __name__ == "__main__":
    SAMPLE_DIR.mkdir(exist_ok=True)
    make_pdf(SAMPLE_DIR / "Machine Learning Foundations.pdf")
    make_pptx(SAMPLE_DIR / "Neural Networks Basics.pptx")
    print("Created:", *(p.name for p in sorted(SAMPLE_DIR.glob("*.p*"))), sep="\n  ")
