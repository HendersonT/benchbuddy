import ChoreForm from '../components/operations/ChoreForm';

export default function NewChore() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Add Chore</h1>
        <p className="text-sm text-gray-500">Define a new recurring lab chore</p>
      </div>
      <ChoreForm />
    </div>
  );
}
