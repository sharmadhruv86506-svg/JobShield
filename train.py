import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

# 1. Load data and join the text columns
df = pd.read_csv("data/fake_job_postings.csv")
columns = ["title", "company_profile", "description", "requirements", "benefits"]
df["text"] = df[columns].fillna("").agg(" ".join, axis=1)

# 2. Remove repeated posts so the same post is not in both training and testing
df = df.drop_duplicates(subset="text")
print("Posts after removing duplicates:", len(df))
print("Fake posts:", int(df["fraudulent"].sum()))

# 3. Split: 70% training, 15% validation, 15% testing
x_train, x_rest, y_train, y_rest = train_test_split(
    df["text"], df["fraudulent"], test_size=0.30,
    stratify=df["fraudulent"], random_state=42)
x_val, x_test, y_val, y_test = train_test_split(
    x_rest, y_rest, test_size=0.50, stratify=y_rest, random_state=42)

# 4. Train three models and choose the best one on validation data
models = {
    "Logistic Regression": LogisticRegression(max_iter=2000, class_weight="balanced"),
    "Naive Bayes": MultinomialNB(),
    "Linear SVM": LinearSVC(class_weight="balanced"),
}
results = []
for name, model in models.items():
    pipeline = make_pipeline(
        TfidfVectorizer(stop_words="english", ngram_range=(1, 2),
                        min_df=2, max_features=50000),
        model)
    pipeline.fit(x_train, y_train)
    score = f1_score(y_val, pipeline.predict(x_val))
    print(f"{name}: validation F1 (fake class) = {score:.3f}")
    results.append((score, name, pipeline))

best_score, best_name, best_model = max(results, key=lambda item: item[0])

# 5. Final check of the chosen model on unseen test data
predicted = best_model.predict(x_test)
report = "\n".join(
    [f"{n}: validation F1 = {s:.3f}" for s, n, _ in results]
    + ["", f"Best model: {best_name}", "",
       classification_report(y_test, predicted, target_names=["Real", "Fake"], digits=3),
       "Confusion matrix (rows = actual, columns = predicted; order Real, Fake):",
       str(confusion_matrix(y_test, predicted))])
print("\n" + report)

with open("results.txt", "w", encoding="utf-8") as file:
    file.write(report)
joblib.dump(best_model, "model.joblib")
print("\nSaved model.joblib and results.txt")