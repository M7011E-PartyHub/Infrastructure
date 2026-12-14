{{- /*
Returns the base chart name, or values.nameOverride if set.
Truncated to 63 characters (Kubernetes DNS label limit) with any trailing hyphen removed.
*/ -}}
{{- define "partyhub-service.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- /*
Returns the resource name for a specific microservice release (e.g., "stats-service").
Defaults to the Helm release name so each deployed service gets its own unique Deployment and Service.
*/ -}}
{{- define "partyhub-service.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{- /*
Standard Kubernetes metadata labels applied to both Deployments and Services.
Includes Helm's managed-by label for easier filtering and debugging.
*/ -}}
{{- define "partyhub-service.labels" -}}
app.kubernetes.io/name: {{ include "partyhub-service.fullname" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{- /*
Immutable selector labels used to link a Service and Deployment to its Pods.
Kept minimal because Kubernetes does not allow changing Deployment selectors after creation.
*/ -}}
{{- define "partyhub-service.selectorLabels" -}}
app.kubernetes.io/name: {{ include "partyhub-service.fullname" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}