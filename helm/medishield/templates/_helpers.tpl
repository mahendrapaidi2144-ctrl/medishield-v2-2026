{{- define "ms.name" -}}{{ .Release.Name }}{{- end -}}
{{- define "ms.labels" -}}
app.kubernetes.io/part-of: medishield
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}
{{- define "ms.image" -}}
{{- $reg := .root.Values.image.registry -}}
{{- if $reg }}{{ $reg }}/{{ .name }}:{{ .root.Values.image.tag }}{{ else }}{{ .name }}:{{ .root.Values.image.tag }}{{ end -}}
{{- end -}}
{{- define "ms.secretName" -}}{{ .Release.Name }}-secrets{{- end -}}
