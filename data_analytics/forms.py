from django import forms

# csv表单类
class CSVUploadForm(forms.Form):
    file = forms.FileField(
        label='选择CSV文件',
        widget=forms.ClearableFileInput(attrs={'accept': '.csv'})
    )
    device_name = forms.CharField(
        label='设备名称',
        max_length=100,
        help_text='数据将存储到IoTDB的该设备路径下'
    )