from django import forms

COMMENT_MAX = 1000
RATING_CHOICES = [(str(i), str(i)) for i in range(1, 6)]


class FeedbackForm(forms.Form):
    rating = forms.TypedChoiceField(
        label="Baho", choices=RATING_CHOICES, coerce=int, widget=forms.RadioSelect,
        error_messages={"required": "1 dan 5 gacha baho tanlang.", "invalid_choice": "1 dan 5 gacha baho tanlang."},
    )
    comment = forms.CharField(label="Izoh (ixtiyoriy)", required=False, max_length=COMMENT_MAX, widget=forms.Textarea(attrs={"rows": 3}))

    def clean_comment(self):
        return self.cleaned_data["comment"].strip()
